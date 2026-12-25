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
"""Mesh files other than ``.obj`` (review slice S10): STL and glTF 2.0,
read and written without a third-party library, and the choice of reader
by the file's extension.

A model records only a mesh file's path, units and up axis
(``ModelMeshConfig``); the extension says which reader reads it, so no
field is added to the scenario format.

**STL** (``.stl``), binary or ASCII. An STL file carries no unit, no up
direction and no colour: the import asks for the first two, as for
``.obj``. Each ``solid`` of an ASCII file is a group (a part); a binary
file is one group, named after the file. Corners at the same point are
joined, so a closed surface stays closed.

**glTF 2.0** (``.gltf`` with its buffers, or ``.glb``). The specification
fixes the unit (metres) and the up direction (+Y): the import records
``units: m`` and ``up_axis: y`` and turns +Y up into +Z up, as for a Y-up
``.obj``. Every node of the default scene that has a mesh is a group,
named after the node (or its mesh), with the node's transform and those
of its parents applied; a node's primitives (triangles only) join into
its group, coloured by the first primitive's ``baseColorFactor``.
Buffers come from the ``.glb`` itself, from ``data:`` URIs, or from files
in the ``.gltf``'s own folder (never another folder, like ``mtllib``).
Compressed meshes (Draco, meshopt) and sparse accessors are refused with
the reason.

:func:`write_gltf` writes the model's parts as one node each, in a
``.glb`` or in a ``.gltf`` with its buffer inside (one file either way),
turned so that the body's +Z is glTF's +Y.

**STEP** (``.step``, ``.stp``; review slice S11), only with the optional
``cascadio`` package (``pip install "spacemissionstudio[step]"``): it
reads the STEP file with Open CASCADE, meshes its solids and gives a
``.glb``, which the glTF reader here reads. cascadio writes the file's
unit as metres, whatever unit the STEP file uses, and keeps the STEP
file's axes (it does not turn them to +Y up), so the import records
``units: m`` and asks only for the up axis. Each part of the STEP
assembly is a group, named after its product, placed by the assembly
and coloured by its colour. The mesh follows the curved faces within
:data:`STEP_ANGLE_RAD` and :data:`STEP_RELATIVE_DEFLECTION`.

**Nastran bulk data** (``.bdf``, ``.nas``; thermal coherence review S5,
decision EE-05): the shell elements of a finite element model, so a
structural mesh can serve as the thermal mesh. ``GRID`` points in the
basic coordinate system, and ``CTRIA3``, ``CQUAD4``, ``CTRIA6`` and
``CQUAD8`` elements (the last two by their corners), in small field,
large field (``GRID*``) or free field (commas). Each property ``PID`` is a
group, named by a HyperMesh or Femap property comment, else
"property <PID>". A quadrilateral is two triangles. Nastran carries no
unit: the import asks for it, and for the up axis. Solid elements, a
``GRID`` in another coordinate system and ``INCLUDE`` are refused or
named, never guessed.

The limits of :mod:`.obj_io` apply: 50 MB per file and 1,000,000
triangles.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import math
import re
import struct
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .geometry import Mesh
from .obj_io import MAX_FILE_BYTES, MAX_TRIANGLES, ObjError, ObjFile, ObjGroup, _convert, read_obj, write_obj

# The readers, by lower-case extension, and the file dialog's name of each kind.
KINDS = {".obj": "Wavefront OBJ", ".stl": "STL", ".gltf": "glTF", ".glb": "glTF binary", ".step": "STEP",
         ".stp": "STEP", ".bdf": "Nastran bulk data", ".nas": "Nastran bulk data"}
# Kinds whose unit or up direction the file format fixes: (units, up axis), None where the import asks.
FIXED_FRAME = {".gltf": ("m", "y"), ".glb": ("m", "y"), ".step": ("m", None), ".stp": ("m", None)}
# How closely a STEP file's curved faces are meshed: the largest angle between neighbouring facets on a
# curve, and the largest gap between a facet and its face as a share of the face's edge length.
STEP_ANGLE_RAD = 0.15  # [rad] about 8.6 deg: 42 sides on a cylinder, 0.4 % less volume
STEP_RELATIVE_DEFLECTION = 0.002  # [-] of each edge's length
# The command that installs the optional STEP reader.
STEP_INSTALL = 'pip install "spacemissionstudio[step]"'


def kind(path) -> str:
    """The lower-case extension of a mesh file the editor reads, or raises ObjError."""
    suffix = Path(path).suffix.lower()
    if suffix not in KINDS:
        raise ObjError(f"{Path(path).name}: not a mesh file this app reads ({', '.join(KINDS)})")
    return suffix


def fixed_frame(path) -> tuple[str | None, str | None] | None:
    """``(units, up axis)`` of a kind whose format fixes either (glTF both,
    STEP the unit), with None for the one it does not; else None."""
    return FIXED_FRAME.get(Path(path).suffix.lower())


def frame_for(path, units: str, up_axis: str) -> tuple[str, str]:
    """The units and up axis to read ``path`` with: the ones its format
    fixes, else ``units`` and ``up_axis``."""
    fixed_units, fixed_up = fixed_frame(path) or (None, None)
    return fixed_units or units, fixed_up or up_axis


def is_step(path) -> bool:
    """Whether ``path`` is a STEP file (``.step`` or ``.stp``, any case)."""
    return Path(path).suffix.lower() in (".step", ".stp")


def step_available() -> bool:
    """Whether the optional STEP reader (``cascadio``) is installed."""
    return importlib.util.find_spec("cascadio") is not None


def read_mesh(path, units: str = "m", up_axis: str = "z") -> ObjFile:
    """Read a mesh file of any kind in :data:`KINDS`, by its extension."""
    suffix = kind(path)
    if suffix == ".obj":
        return read_obj(path, units=units, up_axis=up_axis)
    if suffix == ".stl":
        return read_stl(path, units=units, up_axis=up_axis)
    if is_step(path):
        return read_step(path, up_axis=up_axis)
    if suffix in (".bdf", ".nas"):
        return read_nastran(path, units=units, up_axis=up_axis)
    return read_gltf(path, units=units, up_axis=up_axis)


def write_mesh(path, groups: Sequence[ObjGroup]) -> Path:
    """Write ``groups`` as ``.obj`` (with its ``.mtl``), ``.glb`` or ``.gltf``, by the extension."""
    suffix = Path(path).suffix.lower()
    if suffix in (".gltf", ".glb"):
        return write_gltf(path, groups)
    if suffix == ".obj":
        return write_obj(path, groups)
    raise ObjError(f"{Path(path).name}: write a .obj, .glb or .gltf file")


def companion_files(path) -> list[Path]:
    """The files beside a mesh file that it reads and that go with it when
    it is copied: an ``.obj``'s ``.mtl`` files, a ``.gltf``'s buffer and
    image files (in its own folder only)."""
    path = Path(path)
    suffix = path.suffix.lower()
    names: list[str] = []
    if suffix == ".obj":
        for line in _read_bytes(path).decode("utf-8", "replace").splitlines():
            parts = line.split("#", 1)[0].split()
            if parts and parts[0] == "mtllib":
                names.append(" ".join(parts[1:]))
    elif suffix == ".gltf":
        document = _json(_read_bytes(path), path)
        for item in [*document.get("buffers", []), *document.get("images", [])]:
            uri = item.get("uri") if isinstance(item, dict) else None
            if isinstance(uri, str) and not uri.startswith("data:"):
                names.append(_unquote(uri))
    files = []
    for name in names:
        candidate = path.parent / name
        if _inside(candidate, path.parent) and candidate.is_file():
            files.append(candidate)
    return files


# -- shared --------------------------------------------------------------------------------------------------


def _read_bytes(path: Path) -> bytes:
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ObjError(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    if size > MAX_FILE_BYTES:
        raise ObjError(f"{path}: {size / 1e6:.1f} MB is larger than the {MAX_FILE_BYTES // (1024 * 1024)} MB limit")
    return path.read_bytes()


def _check_triangles(path: Path, count: int) -> None:
    if count > MAX_TRIANGLES:
        raise ObjError(f"{path}: more than {MAX_TRIANGLES:,} triangles; simplify the model first")


def _joined(corners: np.ndarray) -> Mesh:
    """Triangles given by their corner points, (N, 3, 3), as a mesh whose
    corners at the same point share one vertex."""
    points = corners.reshape(-1, 3)
    vertices, inverse = np.unique(points, axis=0, return_inverse=True)
    return Mesh(vertices, inverse.reshape(-1, 3))


def _unique_name(name: str, taken: set[str]) -> str:
    candidate, k = name, 2
    while candidate in taken:
        candidate, k = f"{name} {k}", k + 1
    taken.add(candidate)
    return candidate


def _inside(candidate: Path, folder: Path) -> bool:
    try:
        candidate.resolve().relative_to(folder.resolve())
    except ValueError:
        return False
    return True


def _unquote(uri: str) -> str:
    from urllib.parse import unquote

    return unquote(uri)


# -- STL -----------------------------------------------------------------------------------------------------

_STL_RECORD = np.dtype([("normal", "<f4", 3), ("corners", "<f4", (3, 3)), ("attribute", "<u2")])


def read_stl(path, units: str = "m", up_axis: str = "z") -> ObjFile:
    """Read a binary or ASCII STL file (see the module docstring)."""
    path = Path(path)
    data = _read_bytes(path)
    if len(data) >= 84:
        count = struct.unpack_from("<I", data, 80)[0]
        if len(data) == 84 + 50 * count:  # the size of a binary file, whatever its header says
            _check_triangles(path, count)
            if count == 0:
                raise ObjError(f"{path}: no faces found")
            records = np.frombuffer(data, dtype=_STL_RECORD, count=count, offset=84)
            corners = records["corners"].astype(float)
            return _stl_groups(path, [(path.stem, corners)], units, up_axis)
    return _stl_groups(path, _read_stl_text(path, data), units, up_axis)


_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_VERTEX = re.compile(rf"^\s*vertex\s+({_NUMBER})\s+({_NUMBER})\s+({_NUMBER})\s*$")


def _read_stl_text(path: Path, data: bytes) -> list[tuple[str, np.ndarray]]:
    text = data.decode("utf-8", "replace")
    if not text.lstrip().lower().startswith("solid"):
        raise ObjError(f"{path}: neither a binary STL file (its size does not match) nor an ASCII one ('solid')")
    solids: list[tuple[str, list]] = []
    corners: list | None = None
    loop: list = []
    count = 0
    for number, line in enumerate(text.splitlines(), start=1):
        words = line.split()
        if not words:
            continue
        keyword = words[0].lower()
        if keyword == "solid":
            corners = []
            solids.append((" ".join(words[1:]) or path.stem, corners))
        elif keyword == "vertex":
            match = _VERTEX.match(line)
            if corners is None or match is None:
                raise ObjError(f"{path}, line {number}: a vertex needs three numbers, inside a solid")
            point = tuple(float(v) for v in match.groups())
            if not all(math.isfinite(v) for v in point):
                raise ObjError(f"{path}, line {number}: a vertex coordinate is not finite")
            loop.append(point)
        elif keyword == "endloop":
            if len(loop) < 3:
                raise ObjError(f"{path}, line {number}: a facet needs three vertices")
            for k in range(1, len(loop) - 1):  # a loop of more than three corners: a fan
                corners.append((loop[0], loop[k], loop[k + 1]))
            count += len(loop) - 2
            _check_triangles(path, count)
            loop = []
    groups = [(name, np.asarray(found, dtype=float).reshape(-1, 3, 3)) for name, found in solids if found]
    if not groups:
        raise ObjError(f"{path}: no faces found")
    return groups


def _stl_groups(path: Path, solids, units: str, up_axis: str) -> ObjFile:
    taken: set[str] = set()
    groups = []
    for name, corners in solids:
        if not np.all(np.isfinite(corners)):
            raise ObjError(f"{path}: a vertex coordinate is not finite")
        shape = corners.shape
        converted = _convert(corners.reshape(-1, 3), units, up_axis).reshape(shape)
        groups.append(ObjGroup(_unique_name(name, taken), _joined(converted)))
    return ObjFile(groups)


# -- Nastran bulk data (EE-05) ---------------------------------------------------------------------------------

#: The shell elements read, and how many of their grid fields are corners.
_NASTRAN_SHELLS = {"CTRIA3": 3, "CQUAD4": 4, "CTRIA6": 3, "CQUAD8": 4, "CTRIAR": 3, "CQUADR": 4}
#: Elements that are named as left out: solids, beams and the rest have no shell surface to take.
_NASTRAN_OTHERS = ("CHEXA", "CPENTA", "CTETRA", "CPYRAM", "CBAR", "CBEAM", "CROD", "CONROD", "CELAS1", "CELAS2",
                   "CBUSH", "CONM2", "RBE2", "RBE3", "CSHEAR", "CQUAD", "CTRIA", "CTRIAX6")
_PROPERTY_COMMENTS = (re.compile(r'^\$HMNAME\s+PROP\s+(\d+)\s*"([^"]*)"', re.IGNORECASE),
                      re.compile(r"^\$\s*Femap\s+Property\s+(\d+)\s*:\s*(.+?)\s*$", re.IGNORECASE))


def _nastran_real(text: str) -> float:
    """A Nastran real: ``1.5``, ``1.5E-3``, also ``1.5-3`` and ``-.5+2``
    (the exponent without its E)."""
    value = text.strip().replace("D", "E").replace("d", "e")
    try:
        return float(value)
    except ValueError:
        pass
    match = re.fullmatch(r"([-+]?(?:\d+\.?\d*|\.\d+))([-+]\d+)", value)
    if match is None:
        raise ValueError(text)
    return float(f"{match.group(1)}e{match.group(2)}")


def _nastran_cards(path: Path, text: str):
    """``(line number, [fields])`` of each bulk data card, continuations
    joined: small field (8 characters), large field (``*``, 16) or free
    field (commas)."""
    lines = text.splitlines()
    start = next((k + 1 for k, line in enumerate(lines) if line.strip().upper().startswith("BEGIN BULK")), 0)
    card: list | None = None
    first = 0
    for number, raw in enumerate(lines[start:], start=start + 1):
        line = raw.split("$", 1)[0].rstrip().expandtabs(8)
        if not line.strip():
            continue
        head = line[:8].strip().upper()
        if head.startswith("ENDDATA"):
            break
        if head.startswith("INCLUDE"):
            raise ObjError(f"{path}, line {number}: INCLUDE is not read; write the model as one file")
        if "," in line:
            fields = [f.strip() for f in line.split(",")]
            continued = fields[0] == "" or fields[0].startswith(("+", "*"))
            data = fields[1:] if continued else fields
        elif head.endswith("*") or (head.startswith("*") and card is not None):
            fields = [head] + [line[8 + 16 * k:24 + 16 * k].strip() for k in range(4)]
            continued = head.startswith("*")
            data = fields[1:] if continued else fields
        else:
            fields = [head] + [line[8 * k:8 * k + 8].strip() for k in range(1, 9)]
            continued = head == "" or head.startswith("+")
            data = fields[1:] if continued else fields
        if continued:
            if card is None:
                raise ObjError(f"{path}, line {number}: a continuation line follows no card")
            card += data
            continue
        if card is not None:
            yield first, card
        card, first = [data[0].rstrip("*").upper()] + data[1:], number
    if card is not None:
        yield first, card


def _nastran_grid(path: Path, number: int, card: list) -> tuple[float, float, float]:
    """A GRID card's point in the basic system."""
    cp = card[2] if len(card) > 2 else ""
    if cp not in ("", "0"):
        raise ObjError(f"{path}, line {number}: GRID {card[1]} is in coordinate system {cp}; export "
                       "the grid points in the basic system")
    point = tuple(_nastran_real(card[k]) if len(card) > k and card[k] else 0.0 for k in (3, 4, 5))
    if not all(math.isfinite(v) for v in point):
        raise ObjError(f"{path}, line {number}: GRID {card[1]} has a coordinate that is not finite")
    return point


def _nastran_entries(path: Path, text: str):
    """``(grids, shells, left out)`` of a bulk data file: ``{id: point}``,
    ``[(line, element id, property id, corner grids)]`` and ``{card: count}``
    of the elements that are not shells."""
    grids: dict[int, tuple[float, float, float]] = {}
    shells: list[tuple[int, int, int, list[int]]] = []
    left_out: dict[str, int] = {}
    for number, card in _nastran_cards(path, text):
        name = card[0]
        try:
            if name == "GRID":
                grids[int(card[1])] = _nastran_grid(path, number, card)
            elif name in _NASTRAN_SHELLS:
                corners = [int(card[k]) for k in range(3, 3 + _NASTRAN_SHELLS[name])]
                shells.append((number, int(card[1]), int(card[2] or card[1]), corners))
            elif name in _NASTRAN_OTHERS:
                left_out[name] = left_out.get(name, 0) + 1
        except ObjError:
            raise
        except (IndexError, ValueError) as exc:
            raise ObjError(f"{path}, line {number}: {name} cannot be read ({exc or 'a field is missing'})") from exc
    return grids, shells, left_out


def read_nastran(path, units: str = "m", up_axis: str = "z") -> ObjFile:
    """Read the shell elements of a Nastran bulk data file (see the module
    docstring): a group per property."""
    path = Path(path)
    text = _read_bytes(path).decode("utf-8", "replace")
    names = {}
    for line in text.splitlines():
        for pattern in _PROPERTY_COMMENTS:
            match = pattern.match(line.strip())
            if match:
                names[int(match.group(1))] = match.group(2).strip()
    grids, shells, left_out = _nastran_entries(path, text)
    if not shells:
        raise ObjError(f"{path}: no shell elements (CTRIA3, CQUAD4, CTRIA6, CQUAD8) found")
    by_property: dict[int, list] = {}
    count = 0
    for number, eid, pid, corners in shells:
        missing = [g for g in corners if g not in grids]
        if missing:
            raise ObjError(f"{path}, line {number}: element {eid} names GRID {missing[0]}, which is not in the file")
        points = [grids[g] for g in corners]
        triangles = [(points[0], points[1], points[2])]
        if len(points) == 4:
            triangles.append((points[0], points[2], points[3]))
        by_property.setdefault(pid, []).extend(triangles)
        count += len(triangles)
        _check_triangles(path, count)
    taken: set[str] = set()
    solids = [(_unique_name(names.get(pid, f"property {pid}"), taken), np.asarray(found, dtype=float))
              for pid, found in sorted(by_property.items())]
    read = _stl_groups(path, solids, units, up_axis)
    for name, how_many in sorted(left_out.items()):
        read.warnings.append(f"{how_many} {name} element{'' if how_many == 1 else 's'} left out: only shell elements "
                             "make the surface")
    return read


# -- glTF 2.0 ------------------------------------------------------------------------------------------------

_GLB_MAGIC = 0x46546C67  # "glTF"
_JSON_CHUNK, _BIN_CHUNK = 0x4E4F534A, 0x004E4942
_COMPONENTS = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
_WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
_TRIANGLES = 4
# Required extensions that change nothing this reader reads (materials, textures) or that it reads anyway
# (quantized positions: integer accessors, scaled by their node).
_READABLE_EXTENSIONS = {"KHR_materials_emissive_strength", "KHR_materials_unlit", "KHR_texture_transform",
                        "KHR_materials_ior", "KHR_materials_specular", "KHR_mesh_quantization"}


def _json(data: bytes, path: Path) -> dict:
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ObjError(f"{path}: not a glTF file ({exc})") from exc
    if not isinstance(document, dict):
        raise ObjError(f"{path}: not a glTF file")
    return document


def _glb(path: Path, data: bytes) -> tuple[dict, bytes | None]:
    if len(data) < 20:
        raise ObjError(f"{path}: too short for a .glb file")
    magic, version, length = struct.unpack_from("<III", data, 0)
    if magic != _GLB_MAGIC:
        raise ObjError(f"{path}: not a .glb file")
    if version != 2:
        raise ObjError(f"{path}: glTF version {version}; only 2 is read")
    offset, document, binary = 12, None, None
    while offset + 8 <= min(length, len(data)):
        size, chunk = struct.unpack_from("<II", data, offset)
        body = data[offset + 8:offset + 8 + size]
        if chunk == _JSON_CHUNK and document is None:
            document = _json(body, path)
        elif chunk == _BIN_CHUNK and binary is None:
            binary = body
        offset += 8 + size + (-size % 4)
    if document is None:
        raise ObjError(f"{path}: the .glb has no JSON chunk")
    return document, binary


def _buffers(path: Path, document: dict, binary: bytes | None) -> list[bytes]:
    buffers = []
    for k, buffer in enumerate(document.get("buffers", [])):
        uri = buffer.get("uri")
        if uri is None:
            if binary is None or k != 0:
                raise ObjError(f"{path}: buffer {k} has no data")
            data = binary
        elif uri.startswith("data:"):
            head, _, payload = uri.partition(",")
            if not head.endswith(";base64"):
                raise ObjError(f"{path}: buffer {k} is a data URI that is not base64")
            data = base64.b64decode(payload)
        else:
            file = path.parent / _unquote(uri)
            if not _inside(file, path.parent):
                raise ObjError(f"{path}: buffer {k} ({uri}) is not in the file's own folder")
            data = _read_bytes(file)
        if len(data) < int(buffer.get("byteLength", 0)):
            raise ObjError(f"{path}: buffer {k} is shorter than its byteLength")
        buffers.append(data)
    return buffers


def _accessor(path: Path, document: dict, buffers: list[bytes], index: int) -> np.ndarray:
    try:
        accessor = document["accessors"][index]
    except (KeyError, IndexError, TypeError):
        raise ObjError(f"{path}: accessor {index} does not exist") from None
    if "sparse" in accessor:
        raise ObjError(f"{path}: accessor {index} is sparse; sparse accessors are not read")
    width = _WIDTHS.get(accessor.get("type"))
    component = _COMPONENTS.get(accessor.get("componentType"))
    count = int(accessor.get("count", 0))
    if width is None or component is None:
        raise ObjError(f"{path}: accessor {index} has a type this reader does not know")
    dtype = np.dtype("<" + component)
    if "bufferView" not in accessor:
        return np.zeros((count, width), dtype=dtype)
    view = document["bufferViews"][accessor["bufferView"]]
    data = buffers[view["buffer"]]
    start = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
    element = dtype.itemsize * width
    stride = int(view.get("byteStride", 0)) or element
    end = start + stride * (count - 1) + element if count else start
    if end > int(view.get("byteOffset", 0)) + int(view["byteLength"]) or end > len(data):
        raise ObjError(f"{path}: accessor {index} reaches beyond its buffer")
    raw = np.ndarray((count, width), dtype=dtype, buffer=data, offset=start, strides=(stride, dtype.itemsize))
    values = np.array(raw)
    if accessor.get("normalized") and dtype.kind in "iu":
        values = values.astype(float) / float(np.iinfo(dtype).max)
    return values


def _node_matrix(node: dict) -> np.ndarray:
    if "matrix" in node:
        return np.asarray(node["matrix"], dtype=float).reshape(4, 4).T  # column-major in the file
    t = np.asarray(node.get("translation", [0.0, 0.0, 0.0]), dtype=float)
    x, y, z, w = (float(v) for v in node.get("rotation", [0.0, 0.0, 0.0, 1.0]))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    s = np.asarray(node.get("scale", [1.0, 1.0, 1.0]), dtype=float)
    matrix = np.eye(4)
    matrix[:3, :3] = r * s
    matrix[:3, 3] = t
    return matrix


def _primitive_triangles(path: Path, document: dict, buffers: list[bytes], primitive: dict) -> tuple:
    """``(vertices, triangles)`` of one primitive, in its node's frame."""
    attributes = primitive.get("attributes", {})
    if "POSITION" not in attributes:
        raise ObjError(f"{path}: a mesh primitive has no POSITION")
    vertices = _accessor(path, document, buffers, attributes["POSITION"]).astype(float)
    if vertices.shape[1] != 3:
        raise ObjError(f"{path}: POSITION must be VEC3")
    if "indices" in primitive:
        indices = _accessor(path, document, buffers, primitive["indices"]).reshape(-1).astype(np.int64)
    else:
        indices = np.arange(len(vertices), dtype=np.int64)
    if len(indices) % 3:
        raise ObjError(f"{path}: a triangle list's index count is not a multiple of 3")
    if len(indices) and (indices.min() < 0 or indices.max() >= len(vertices)):
        raise ObjError(f"{path}: a triangle names a vertex that does not exist")
    return vertices, indices.reshape(-1, 3)


def read_gltf(path, units: str = "m", up_axis: str = "y", data: bytes | None = None) -> ObjFile:
    """Read a ``.gltf`` or ``.glb`` file (see the module docstring), or
    ``data``, a ``.glb`` made from ``path``."""
    path = Path(path)
    try:
        return _read_gltf(path, units, up_axis, data)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        if isinstance(exc, ObjError):
            raise
        raise ObjError(f"{path}: the glTF file is malformed ({type(exc).__name__}: {exc})") from exc


def read_step(path, up_axis: str = "z") -> ObjFile:
    """Read a STEP file through the optional ``cascadio`` package (see the
    module docstring); its parts come in metres, with ``up_axis`` up."""
    path = Path(path)
    if not step_available():
        raise ObjError(f"{path.name}: reading STEP files needs the optional STEP reader. Install it with "
                       f"{STEP_INSTALL}, or export the model from the CAD tool as glTF, STL or .obj")
    import cascadio

    data = _read_bytes(path)
    try:
        glb = cascadio.load(data, file_type="step", tol_linear=STEP_RELATIVE_DEFLECTION, tol_angular=STEP_ANGLE_RAD,
                            tol_relative=True, merge_primitives=True, use_parallel=False)
    except Exception as exc:  # noqa: BLE001 -- a third-party reader: any failure is the file's problem to report
        raise ObjError(f"{path}: the STEP reader failed ({type(exc).__name__}: {exc})") from exc
    if not glb:
        raise ObjError(f"{path}: not a STEP file the reader understands (no solid could be read)")
    return read_gltf(path, units="m", up_axis=up_axis, data=bytes(glb))


def _read_gltf(path: Path, units: str, up_axis: str, data: bytes | None = None) -> ObjFile:
    data = _read_bytes(path) if data is None else data
    document, binary = _glb(path, data) if data[:4] == b"glTF" else (_json(data, path), None)
    version = str(document.get("asset", {}).get("version", ""))
    if not version.startswith("2"):
        raise ObjError(f"{path}: glTF version {version or 'unknown'}; only 2.0 is read")
    required = set(document.get("extensionsRequired", [])) - _READABLE_EXTENSIONS
    if required:
        raise ObjError(f"{path}: needs {', '.join(sorted(required))}, which this reader does not support "
                       "(export the file without mesh compression)")
    buffers = _buffers(path, document, binary)
    nodes, meshes = document.get("nodes", []), document.get("meshes", [])
    materials = document.get("materials", [])
    scenes = document.get("scenes", [])
    scene = scenes[int(document.get("scene", 0))] if scenes else {"nodes": list(range(len(nodes)))}
    warnings: list[str] = []
    taken: set[str] = set()
    found: list[tuple[str, np.ndarray, np.ndarray, tuple | None]] = []
    count = 0
    stack = [(int(k), np.eye(4)) for k in reversed(scene.get("nodes", []))]
    visited: set[int] = set()
    while stack:
        index, parent = stack.pop()
        if index in visited or not 0 <= index < len(nodes):
            raise ObjError(f"{path}: the node tree names node {index} twice or not at all")
        visited.add(index)
        node = nodes[index]
        world = parent @ _node_matrix(node)
        stack.extend((int(child), world) for child in reversed(node.get("children", [])))
        if "mesh" not in node:
            continue
        mesh = meshes[node["mesh"]]
        parts, color = [], None
        for primitive in mesh.get("primitives", []):
            if primitive.get("mode", _TRIANGLES) != _TRIANGLES:
                warnings.append(f"node {node.get('name', index)}: a primitive of points or lines is left out")
                continue
            vertices, triangles = _primitive_triangles(path, document, buffers, primitive)
            count += len(triangles)
            _check_triangles(path, count)
            placed = vertices @ world[:3, :3].T + world[:3, 3]
            if np.linalg.det(world[:3, :3]) < 0.0:  # a mirroring transform turns the winding inside out
                triangles = triangles[:, ::-1]
            parts.append((placed, triangles))
            if color is None and "material" in primitive:
                factor = materials[primitive["material"]].get("pbrMetallicRoughness", {}).get("baseColorFactor")
                if factor is not None:
                    color = tuple(min(max(float(v), 0.0), 1.0) for v in factor[:3])
        if not parts:
            continue
        offsets = np.cumsum([0] + [len(v) for v, _ in parts[:-1]])
        vertices = np.concatenate([v for v, _ in parts])
        triangles = np.concatenate([t + o for (_, t), o in zip(parts, offsets)])
        name = node.get("name") or mesh.get("name") or f"node {index}"
        found.append((_unique_name(str(name), taken), vertices, triangles, color))
    if not found:
        raise ObjError(f"{path}: no triangles found")
    groups = []
    for name, vertices, triangles, color in found:
        if not np.all(np.isfinite(vertices)):
            raise ObjError(f"{path}: a vertex coordinate is not finite")
        used, remapped = np.unique(triangles, return_inverse=True)
        mesh = Mesh(_convert(vertices[used], units, up_axis), remapped.reshape(-1, 3))
        groups.append(ObjGroup(name, mesh, color))
    return ObjFile(groups, warnings)


def _padded(data: bytes, fill: bytes) -> bytes:
    return data + fill * (-len(data) % 4)


def write_gltf(path, groups: Sequence[ObjGroup]) -> Path:
    """Write ``groups`` (body frame, +Z up, metres) as glTF 2.0: a ``.glb``,
    or a ``.gltf`` holding its buffer as a ``data:`` URI. Returns the path."""
    path = Path(path)
    blob = bytearray()
    views, accessors, meshes, nodes, materials = [], [], [], [], []
    for k, group in enumerate(groups):
        v = group.mesh.vertices
        positions = np.column_stack([v[:, 0], v[:, 2], -v[:, 1]]).astype("<f4")  # +Z up -> glTF's +Y up
        indices = np.ascontiguousarray(group.mesh.triangles, dtype="<u4")
        for array, target in ((positions, 34962), (indices, 34963)):
            views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
            blob += array.tobytes()
            blob += b"\0" * (-len(blob) % 4)
        accessors.append({"bufferView": 2 * k, "componentType": 5126, "count": len(positions), "type": "VEC3",
                          "min": [float(x) for x in positions.min(axis=0)],
                          "max": [float(x) for x in positions.max(axis=0)]})
        accessors.append({"bufferView": 2 * k + 1, "componentType": 5125, "count": int(indices.size),
                          "type": "SCALAR"})
        r, g, b = group.color if group.color is not None else (0.7, 0.7, 0.7)
        materials.append({"name": f"{group.name} colour", "doubleSided": False,
                          "pbrMetallicRoughness": {"baseColorFactor": [float(r), float(g), float(b), 1.0],
                                                   "metallicFactor": 0.0, "roughnessFactor": 0.8}})
        meshes.append({"name": group.name, "primitives": [{"attributes": {"POSITION": 2 * k}, "indices": 2 * k + 1,
                                                            "material": k, "mode": _TRIANGLES}]})
        nodes.append({"name": group.name, "mesh": k})
    document = {"asset": {"version": "2.0", "generator": "SpaceMissionStudio"},
                "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes, "meshes": meshes,
                "materials": materials, "accessors": accessors, "bufferViews": views,
                "buffers": [{"byteLength": len(blob)}]}
    if path.suffix.lower() == ".glb":
        text = _padded(json.dumps(document, separators=(",", ":")).encode("utf-8"), b" ")
        binary = _padded(bytes(blob), b"\0")
        length = 12 + 8 + len(text) + 8 + len(binary)
        path.write_bytes(struct.pack("<III", _GLB_MAGIC, 2, length) + struct.pack("<II", len(text), _JSON_CHUNK)
                         + text + struct.pack("<II", len(binary), _BIN_CHUNK) + binary)
    else:
        document["buffers"][0]["uri"] = "data:application/octet-stream;base64," + base64.b64encode(blob).decode()
        path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    return path


@dataclass
class GltfNode:
    """One node of :func:`write_gltf_tree`: a name, an optional mesh
    (``ObjGroup``, in the node's own frame, metres), its place in its
    parent (``translation``, ``rotation`` as a unit quaternion ``[x, y, z,
    w]``), its children (indices into the node list) and its glTF
    ``extensions``."""

    name: str
    group: ObjGroup | None = None
    translation: list | None = None
    rotation: list | None = None
    children: list = field(default_factory=list)
    extensions: dict = field(default_factory=dict)


def write_gltf_tree(path, nodes: Sequence[GltfNode], roots: Sequence[int], extensions: dict | None = None,
                    extensions_used: Sequence[str] = ()) -> Path:
    """Write a glTF 2.0 scene of ``nodes`` (the scene's top nodes are
    ``roots``) with the root ``extensions``, named in ``extensionsUsed``
    (never ``extensionsRequired``: a viewer without them still shows the
    model). The vertices are written as given: the caller turns the frame
    (a top node's rotation). A ``.glb``, or a ``.gltf`` with its buffer as a
    ``data:`` URI, as :func:`write_gltf`. Returns the path."""
    path = Path(path)
    blob = bytearray()
    views, accessors, meshes, materials, out = [], [], [], [], []
    for node in nodes:
        entry: dict = {"name": node.name}
        if node.group is not None and len(node.group.mesh.triangles):
            positions = np.ascontiguousarray(node.group.mesh.vertices, dtype="<f4")
            indices = np.ascontiguousarray(node.group.mesh.triangles, dtype="<u4")
            first = len(accessors)
            for array, target in ((positions, 34962), (indices, 34963)):
                views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
                blob += array.tobytes()
                blob += b"\0" * (-len(blob) % 4)
            accessors.append({"bufferView": first, "componentType": 5126, "count": len(positions), "type": "VEC3",
                              "min": [float(x) for x in positions.min(axis=0)],
                              "max": [float(x) for x in positions.max(axis=0)]})
            accessors.append({"bufferView": first + 1, "componentType": 5125, "count": int(indices.size),
                              "type": "SCALAR"})
            r, g, b = node.group.color if node.group.color is not None else (0.7, 0.7, 0.7)
            materials.append({"name": f"{node.group.name} colour", "doubleSided": False,
                              "pbrMetallicRoughness": {"baseColorFactor": [float(r), float(g), float(b), 1.0],
                                                       "metallicFactor": 0.0, "roughnessFactor": 0.8}})
            meshes.append({"name": node.group.name, "primitives": [{"attributes": {"POSITION": first},
                                                                     "indices": first + 1,
                                                                     "material": len(materials) - 1,
                                                                     "mode": _TRIANGLES}]})
            entry["mesh"] = len(meshes) - 1
        if node.translation is not None:
            entry["translation"] = [float(v) for v in node.translation]
        if node.rotation is not None:
            entry["rotation"] = [float(v) for v in node.rotation]
        if node.children:
            entry["children"] = list(node.children)
        if node.extensions:
            entry["extensions"] = node.extensions
        out.append(entry)
    document: dict = {"asset": {"version": "2.0", "generator": "SpaceMissionStudio"}}
    if extensions_used:
        document["extensionsUsed"] = list(extensions_used)
    if extensions:
        document["extensions"] = extensions
    document.update({"scene": 0, "scenes": [{"nodes": list(roots)}], "nodes": out, "meshes": meshes,
                     "materials": materials, "accessors": accessors, "bufferViews": views,
                     "buffers": [{"byteLength": len(blob)}]})
    if not meshes:
        for key in ("meshes", "materials", "accessors", "bufferViews", "buffers"):
            document.pop(key)
    _write_document(path, document, bytes(blob))
    return path


def _write_document(path: Path, document: dict, blob: bytes) -> None:
    """A glTF ``document`` and its one buffer ``blob``: as a ``.glb``, or as
    a ``.gltf`` holding the buffer as a ``data:`` URI."""
    if path.suffix.lower() == ".glb":
        text = _padded(json.dumps(document, separators=(",", ":")).encode("utf-8"), b" ")
        if blob:
            binary = _padded(blob, b"\0")
            length = 12 + 8 + len(text) + 8 + len(binary)
            path.write_bytes(struct.pack("<III", _GLB_MAGIC, 2, length) + struct.pack("<II", len(text), _JSON_CHUNK)
                             + text + struct.pack("<II", len(binary), _BIN_CHUNK) + binary)
        else:
            path.write_bytes(struct.pack("<III", _GLB_MAGIC, 2, 12 + 8 + len(text))
                             + struct.pack("<II", len(text), _JSON_CHUNK) + text)
    else:
        if blob:
            document["buffers"][0]["uri"] = "data:application/octet-stream;base64," + base64.b64encode(blob).decode()
        path.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
