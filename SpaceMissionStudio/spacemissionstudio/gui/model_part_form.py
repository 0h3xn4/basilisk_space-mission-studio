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
"""The model editor's part form as the C++ page ``model.part`` (decision
CPP-12): what the page offers for a part, its fields under the names that
:class:`.model_editor_dialog.ModelEditorDialog` has for those of its own
form, and a change of the page put into the part."""

from __future__ import annotations

import dataclasses

from PySide6.QtWidgets import QCheckBox, QTableWidget, QWidget

from ..schema.scenario import MODEL_SHAPE_DIMENSIONS, MODEL_SHAPE_FACES, FacePropertyConfig, ModelPartConfig
from . import native_pages
from .model_property_tabs import face_optics, material_choices

DIMENSION_LABELS = {"x": "Length x", "y": "Length y", "z": "Length z", "width_across_flats": "Width across flats",
                    "height": "Height", "diameter": "Diameter", "base_diameter": "Base diameter", "width": "Width (x)",
                    "length": "Length (y)", "thickness": "Thickness (z)"}
_VECTORS = ("position_b_m", "rotation_deg", "scale")
_WHOLE = ("sides", "segments")
# In the page's record, but applied once their typing has ended (``editingFinished``).
TYPED = ("name", "subsystem")


def mesh_source(model, part: ModelPartConfig) -> str:
    """Which group of which file a part of the shape "mesh" is."""
    known = part.mesh_index is not None and part.mesh_index < len(model.meshes)
    mesh = model.meshes[part.mesh_index] if known else None
    return f"group '{part.mesh_group}' of {mesh.path if mesh else '?'}" + (
        f" ({mesh.units}, {mesh.up_axis} up)" if mesh else "")


def maturity_choices(policy, current: str) -> list[tuple[str, str]]:
    """``(value, text)`` of the maturity categories of ``policy``; ``current``
    stays a choice when it is none of them."""
    choices = [("", "(none)")]
    choices += [(category, f"{label} ({margin:g} % growth)" if isinstance(margin, (int, float)) else str(label))
                for category, (label, margin) in policy.categories.items()]
    if current and current not in policy.categories:
        choices.append((current, f"{current} (not in {policy.name})"))
    return choices


def _faces(model, part: ModelPartConfig) -> list[FacePropertyConfig]:
    return [face for face in model.face_properties if face.part == part.name]


def offers(model, part: ModelPartConfig, policy) -> dict:
    """What the page needs beside the part. Pages with the same offers show
    each other's parts."""
    used = {part.material, *(face.material for face in _faces(model, part))}
    return {
        "shape": part.shape, "from": mesh_source(model, part) if part.shape == "mesh" else "",
        "dimensions": [{"value": key, "text": DIMENSION_LABELS.get(key, key)}
                       for key in ([] if part.shape == "mesh" else MODEL_SHAPE_DIMENSIONS[part.shape])],
        "faces": list(MODEL_SHAPE_FACES[part.shape]),
        "groups": [{"value": "", "text": "(none)"}, *({"value": g.name, "text": g.name} for g in model.groups)],
        "materials": [{"value": name, "text": text, "optics": face_optics(model, name)}
                      for name, text in material_choices(model, used)],
        "maturities": [{"value": value, "text": text} for value, text in maturity_choices(policy, part.maturity)],
        "policy": policy.name, "alone": len(model.parts) < 2}


def record(model, part: ModelPartConfig) -> dict:
    """The part as the page shows it."""
    return dataclasses.asdict(part) | {"faces": [
        {key: value for key, value in dataclasses.asdict(face).items() if key != "part"} for face in _faces(model, part)]}


def fields(page: native_pages.NativePage, shape: str) -> dict:
    """The page's fields, as ``ModelEditorDialog.part_widgets`` names them."""
    shown = {}
    for path in page.paths():
        if "[" in path or path in ("excluded_faces", "faces", "no mass"):
            continue
        shown["dim:" + path.removeprefix("dimensions_m.") if path.startswith("dimensions_m.") else path] = page.field(path)
    for name in _VECTORS:
        if f"{name}[0]" in page.paths():
            shown[name] = [page.field(f"{name}[{k}]") for k in range(3)]
    for part in shown["place"].findChildren(QWidget):
        if part.objectName():
            setattr(shown["place"], part.objectName(), part)
    if MODEL_SHAPE_FACES[shape]:
        shown |= {f"face:{tick.text()}": tick for tick in page.field("excluded_faces").findChildren(QCheckBox)}
        shown["face_properties"] = page.field("faces").findChild(QTableWidget)
    return shown


def put(model, part: ModelPartConfig, path: str, value) -> str:
    """The page's change of ``path`` to ``value``, in ``part`` or in the
    model's face properties. Returns the field that changed."""
    if path == "faces":
        _put_faces(model, part, value)
        return path
    if path.startswith("dimensions_m."):
        part.dimensions_m[path.removeprefix("dimensions_m.")] = float(value)
        return path
    name, bracket, index = path.partition("[")
    if bracket:
        numbers = [float(v) for v in getattr(part, name)]
        numbers[int(index.rstrip("]"))] = float(value)
        value = numbers
    elif type(value) is int and name not in _WHOLE:
        value = float(value)
    setattr(part, name, value)
    return name


def _put_faces(model, part: ModelPartConfig, own: list[dict]) -> None:
    """The faces with something of their own, each entry of the model kept in
    its place."""
    new = {one["face"]: one for one in own}
    for face in _faces(model, part):
        one = new.pop(face.face, None)
        if one is None:
            model.face_properties.remove(face)
            continue
        face.material = one["material"]
        for name, number in _coefficients(one).items():
            setattr(face, name, number)
    for one in new.values():
        model.face_properties.append(FacePropertyConfig(part.name, one["face"], one["material"], **_coefficients(one)))


def _coefficients(one: dict) -> dict:
    return {name: None if one[name] is None else float(one[name]) for name in ("diffuse_coeff", "specular_coeff")}
