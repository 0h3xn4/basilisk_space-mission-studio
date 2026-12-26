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
"""The project material library file (thermal review R10, decisions
ML-01 to ML-07): the user's own optics and materials, kept in one JSON
file that several scenarios share.

A file holds a list of materials, each with the fields of a model's own
material (``schema.model.MaterialConfig``): density, specific heat,
conductivity, the optics at the beginning of life and, where they
degrade, at the end of life with the mission age they are reached at,
and a source.

A model links a file (``model.material_library``: its path and SHA-256)
and keeps a copy of its materials, marked ``library: true``. A run reads
only the scenario, never the file, so a run stays reproducible from the
scenario alone (ML-02). :func:`status` compares the file with the copies,
and :func:`link` copies the file's materials again.
"""

from __future__ import annotations

import dataclasses
import json
from dataclasses import dataclass
from pathlib import Path

from ..hashing import file_sha256
from ..schema.base import ScenarioValidationError
from ..schema.model import MaterialConfig, MaterialLibraryConfig
from . import materials as built_in

#: The ``format`` of a library file, and its version.
FORMAT = "SpaceMissionStudio material library"
VERSION = 1
#: The suffix the file dialogs offer.
SUFFIX = ".materials.json"


class LibraryError(ValueError):
    """A library file that cannot be read, or a link that cannot be made."""


@dataclass(frozen=True)
class Status:
    """How a model's linked library stands against its file.

    ``state`` is ``"same"`` (the copies are the file's materials),
    ``"changed"`` (they differ: ``added``, ``removed`` and ``differ``
    name the materials), ``"missing"`` (the file cannot be read: ``text``
    says why) or ``"none"`` (no library linked)."""

    state: str
    text: str
    added: tuple = ()
    removed: tuple = ()
    differ: tuple = ()


def _material(entry, where: str) -> MaterialConfig:
    if not isinstance(entry, dict):
        raise LibraryError(f"{where}: a material must be an object")
    names = {f.name for f in dataclasses.fields(MaterialConfig)} - {"library"}
    unknown = sorted(set(entry) - names)
    if unknown:
        raise LibraryError(f"{where}: unexpected field(s) {unknown}")
    if "name" not in entry:
        raise LibraryError(f"{where}: a material needs a name")
    material = MaterialConfig(**entry)
    try:
        material.validate(where)
    except (ScenarioValidationError, TypeError, ValueError) as exc:
        raise LibraryError(str(exc)) from None
    return material


def from_dict(data, where: str = "library") -> list[MaterialConfig]:
    """The materials of a library file's JSON ``data``, validated: the
    format and version, unique names, and no name of a built-in material
    (ML-04: a name means one material everywhere)."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise LibraryError(f"{where}: not a material library (its \"format\" must be {FORMAT!r})")
    version = data.get("version")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise LibraryError(f"{where}: \"version\" must be a whole number from 1")
    if version > VERSION:
        raise LibraryError(f"{where}: version {version} is newer than this SpaceMissionStudio reads ({VERSION}); "
                           "update SpaceMissionStudio to open it")
    unknown = sorted(set(data) - {"format", "version", "materials"})
    if unknown:
        raise LibraryError(f"{where}: unexpected field(s) {unknown}")
    entries = data.get("materials", [])
    if not isinstance(entries, list):
        raise LibraryError(f"{where}: \"materials\" must be a list")
    materials = [_material(entry, f"{where}: materials[{k}]") for k, entry in enumerate(entries)]
    names = [m.name for m in materials]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise LibraryError(f"{where}: material names must be unique, {twice} appear more than once")
    clash = sorted(set(names) & set(built_in.MATERIALS))
    if clash:
        raise LibraryError(f"{where}: {clash} are names of built-in materials; give the library's own another name")
    return materials


def entry(material: MaterialConfig) -> dict:
    """One material as the file writes it: its set fields only."""
    data = dataclasses.asdict(material)
    data.pop("library", None)
    return {key: value for key, value in data.items() if value is not None and value != ""} | {"name": material.name}


def to_dict(materials) -> dict:
    """A library file's JSON for ``materials``, sorted by name so two saves
    of the same materials are the same file."""
    return {"format": FORMAT, "version": VERSION,
            "materials": [entry(m) for m in sorted(materials, key=lambda m: m.name)]}


def read(path) -> list[MaterialConfig]:
    """The materials of library file ``path``."""
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LibraryError(f"{path}: no such file") from None
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise LibraryError(f"{path}: cannot be read ({exc})") from None
    return from_dict(data, path.name)


def write(path, materials) -> None:
    """Writes ``materials`` to library file ``path`` (validated first)."""
    data = to_dict(materials)
    from_dict(data, Path(path).name)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def resolve(path: str, base_dir) -> Path:
    """``path`` as the model stores it, relative to the scenario's folder
    ``base_dir`` (or the working folder without one)."""
    candidate = Path(path)
    return candidate if candidate.is_absolute() or base_dir is None else Path(base_dir) / candidate


def stored_path(path, base_dir) -> str:
    """How a model stores ``path``: relative to the scenario's folder where
    it is inside it (so a project folder moves as a whole), else absolute."""
    path = Path(path).resolve()
    if base_dir is not None:
        try:
            return path.relative_to(Path(base_dir).resolve()).as_posix()
        except ValueError:
            pass
    return str(path)


def copies(model) -> list[MaterialConfig]:
    """The model's materials that came from its library file."""
    return [m for m in model.materials if m.library]


def _same(a: MaterialConfig, b: MaterialConfig) -> bool:
    return entry(a) == entry(b)


def status(model, base_dir) -> Status:
    """How ``model``'s linked library stands against its file."""
    link_ = getattr(model, "material_library", None) if model is not None else None
    if link_ is None:
        return Status("none", "No material library is linked.")
    try:
        materials = read(resolve(link_.path, base_dir))
    except LibraryError as exc:
        return Status("missing", f"The library file cannot be read: {exc}. The model keeps its copies.")
    own = {m.name: m for m in copies(model)}
    found = {m.name: m for m in materials}
    added = tuple(sorted(set(found) - set(own)))
    removed = tuple(sorted(set(own) - set(found)))
    differ = tuple(sorted(n for n in set(own) & set(found) if not _same(own[n], found[n])))
    if not (added or removed or differ):
        return Status("same", f"The model's {len(own)} library materials are the file's.")
    parts = [f"{label}: {', '.join(names)}" for label, names in
             (("new in the file", added), ("gone from the file", removed), ("changed", differ)) if names]
    return Status("changed", "The library file differs from the model's copies (" + "; ".join(parts) + ").",
                  added, removed, differ)


def link(model, path, base_dir) -> list[str]:
    """Links library file ``path`` to ``model`` and copies its materials in
    (ML-03): the model's earlier library copies are replaced, its own
    materials stay. Refused, with nothing changed, when an own material
    has a library material's name, or when a part, a face or the thermal
    model still names a library material that the file no longer has
    (``users`` gives them: a callable name -> list of users). Returns the
    names of the materials copied."""
    materials = read(path)
    names = {m.name for m in materials}
    own = [m for m in model.materials if not m.library]
    clash = sorted(names & {m.name for m in own})
    if clash:
        raise LibraryError(f"the model has its own materials named {clash}; rename them or the library's first")
    gone = sorted({m.name for m in copies(model)} - names)
    used = [name for name in gone if _used(model, name)]
    if used:
        raise LibraryError(f"the file no longer has {used}, which the model's parts or faces use; give them "
                           "another material first")
    model.materials = own + [dataclasses.replace(m, library=True) for m in sorted(materials, key=lambda m: m.name)]
    model.material_library = MaterialLibraryConfig(stored_path(path, base_dir), file_sha256(path))
    return sorted(names)


def unlink(model) -> None:
    """Ends the link: the copies become the model's own materials."""
    model.materials = [dataclasses.replace(m, library=None) for m in model.materials]
    model.material_library = None


def _used(model, name: str) -> bool:
    return (any(p.material == name for p in model.parts)
            or any(f.material == name for f in model.face_properties))
