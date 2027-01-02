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
"""A scenario's own files, and their copy when the scenario is saved in
another folder (decision SAF-1).

:func:`references` lists every file a scenario names: a 3D model's meshes
and the project configuration (relative to the scenario file's folder),
and the space-weather and MSFC files (relative to the working folder, as
``engine.spaceweather`` opens them). The reproduction bundle
(:mod:`spacemissionstudio.reproduction`) copies them all.

Save As, Customize and the command line's ``--out`` copy the files named
relative to the scenario's folder into the new folder, at the same
relative path, so the saved scenario finds them (:func:`plan_copy`,
:func:`copy_files`). The rules:

- an absolute path stays as it is, and nothing is copied for it, but for a
  file of the app itself (a satellite of the gallery with a mesh) or of a
  satellite that the user saved into the gallery: a save, also in the same
  folder, copies it, since the app may move or change and the user may
  delete the satellite;
- the files that a mesh file reads and that go with it (an ``.obj``'s
  ``.mtl``, a ``.gltf``'s buffers) are copied with it;
- a file already in the new folder with the same SHA-256 is not copied
  again;
- a different file at that place is not overwritten unless the caller
  says so (the app asks; the command line refuses: :func:`copy_for_save`);
- a file that is not found, or a path that leaves the folder (``..``), is
  not copied, and the plan says why;
- a built-in template's own file (in the app's ``scenarios`` folder, such
  as template 43's ``../meshes/...``) is copied to its place under that
  folder (``meshes/...``), and the saved scenario names the copy.
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePath

from .hashing import file_sha256

#: :attr:`OwnFile.state` values.
COPY = "copy"  # not in the new folder yet: copied
SAME = "same"  # the same file (SHA-256) is there already: not copied
DIFFERS = "differs"  # a different file is there: overwritten only when the caller says so
MISSING = "missing"  # not found where the scenario names it: not copied
OUTSIDE = "outside"  # the path leaves the scenario's folder (".."): not copied

#: The folder with the 3D files in each satellite that the user saved into the gallery (``engine.own_satellites``).
OWN_SATELLITE_MESHES = "meshes"


class FileCopyError(Exception):
    """The scenario's files could not all be copied: a different file is in
    the way, and the caller did not allow an overwrite."""


def sha256(path) -> str:
    """The SHA-256 of the file at ``path``, as hex digits (``hashing.file_sha256``)."""
    return file_sha256(path)


def resolve(given: str, base_dir) -> Path:
    """``given`` as a path: as it is when absolute (or with no
    ``base_dir``), else relative to ``base_dir``."""
    path = Path(given).expanduser()
    return path if path.is_absolute() or base_dir is None else Path(base_dir) / path


def references(scenario):
    """(role, owner, attribute, path given, relative to the scenario's
    folder) of each file ``scenario`` names; ``owner.attribute`` holds
    the path. A model's meshes and the project configuration are read
    relative to the scenario file's folder; the space-weather files
    relative to the working folder, as ``engine.spaceweather`` opens them."""
    for sc in scenario.spacecraft:
        if sc.model is not None:
            for index, mesh in enumerate(sc.model.meshes):
                yield f"spacecraft[{sc.name}].model.meshes[{index}]", mesh, "path", mesh.path, True
    if scenario.config_file:
        yield "config_file", scenario, "config_file", scenario.config_file, True
    weather = scenario.space_weather
    if weather.source == "local_file" and weather.local_file_path:
        yield "space_weather.local_file_path", weather, "local_file_path", weather.local_file_path, False
    if weather.msfc_file_path:
        yield "space_weather.msfc_file_path", weather, "msfc_file_path", weather.msfc_file_path, False


@dataclass
class OwnFile:
    """One file a scenario names relative to its folder, and what a save in
    another folder does with it."""

    role: str  # as :func:`references` names it
    reference: str  # the path as the scenario names it
    source: Path  # where it is now
    target: Path | None  # where the copy goes; None when it is not copied (MISSING, OUTSIDE)
    saved_reference: str  # the path the saved scenario names: the reference, or a template's file's new place
    state: str  # COPY, SAME, DIFFERS, MISSING or OUTSIDE

    def problem(self) -> str:
        """Why the file is not copied, or "" when it is (or need not be)."""
        if self.state == MISSING:
            return f"{self.reference} ({self.role}) was not found in {self.source.parent}: not copied"
        if self.state == OUTSIDE:
            return f"{self.reference} ({self.role}) is outside the scenario's folder: not copied"
        return ""


@dataclass
class CopyPlan:
    """What a save from ``old_dir`` into ``new_dir`` copies."""

    old_dir: Path
    new_dir: Path
    files: list[OwnFile] = field(default_factory=list)

    def of(self, *states: str) -> list[OwnFile]:
        return [f for f in self.files if f.state in states]

    @property
    def conflicts(self) -> list[OwnFile]:
        """The files with a different file at their place in the new folder."""
        return self.of(DIFFERS)

    @property
    def refused(self) -> list[OwnFile]:
        """The files not copied: not found, or outside the folder."""
        return self.of(MISSING, OUTSIDE)

    @property
    def moved(self) -> list[OwnFile]:
        """The files the saved scenario names at another path."""
        return [f for f in self.files if f.saved_reference != f.reference]

    def problems(self) -> list[str]:
        return [f.problem() for f in self.refused]


def _same_folder(a: Path, b: Path) -> bool:
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def _inside(path: Path, folder: Path) -> bool:
    try:
        path.resolve().relative_to(folder.resolve())
    except (OSError, ValueError):
        return False
    return True


def _own_root(old_dir: Path) -> Path | None:
    """The app's ``scenarios`` folder when ``old_dir`` is the built-in
    templates' folder: a template's own files are under it."""
    from .scenarios.catalog import TEMPLATES_DIR

    return TEMPLATES_DIR.parent if _same_folder(old_dir, TEMPLATES_DIR) else None


def own_satellites_folder() -> Path:
    """Where the satellites are that the user saved into the gallery
    (``engine.own_satellites``), a folder for each."""
    return Path.home() / ".spacemissionstudio" / "satellites"


def _place_of_satellite_file(path: Path) -> PurePath | None:
    """Where a saved scenario has its copy of ``path``, a 3D file of a
    satellite in :func:`own_satellites_folder` (``meshes/...``); None for
    any other file."""
    try:
        parts = path.resolve().relative_to(own_satellites_folder().resolve()).parts
    except (OSError, ValueError):
        return None
    return PurePath(*parts[1:]) if len(parts) > 2 and parts[1] == OWN_SATELLITE_MESHES else None


def _app_file(given: str) -> PurePath | None:
    """Where the copy of ``given``, the absolute path of a file of the app's
    ``scenarios`` folder or of a satellite of the user's, goes in a
    scenario's folder; None for any other path."""
    from .scenarios.catalog import TEMPLATES_DIR

    path = Path(given).expanduser()
    if not path.is_absolute():
        return None
    if (place := _place_of_satellite_file(path)) is not None:
        return place
    if not _inside(path, TEMPLATES_DIR.parent):
        return None
    return PurePath(path.resolve().relative_to(TEMPLATES_DIR.parent.resolve()))


def _read_with(mesh: Path) -> list[Path]:
    """The files that go with the mesh file ``mesh``; none when it cannot
    be read, which a run or the model editor then says."""
    from .model3d.mesh_files import ObjError, companion_files

    try:
        return companion_files(mesh)
    except (OSError, ObjError):
        return []


def plan_copy(scenario, old_dir, new_dir) -> CopyPlan:
    """The copy of ``scenario``'s own files (those named relative to its
    folder) from ``old_dir`` into ``new_dir``, and of the app's files that
    it names. Nothing is copied: see :func:`copy_files`. When both are the
    same folder, only the app's files are in the plan."""
    old_dir, new_dir = Path(old_dir), Path(new_dir)
    plan = CopyPlan(old_dir, new_dir)
    stays = _same_folder(old_dir, new_dir)
    own_root = _own_root(old_dir)
    seen = set()

    def add(role: str, given: str, source: Path, target: Path, saved: str) -> None:
        if target.exists() and (not target.is_file() or sha256(target) != sha256(source)):
            state = DIFFERS
        else:
            state = SAME if target.exists() else COPY
        if (target, state) in seen:  # one file named twice (two parts of one mesh)
            state = SAME
        seen.add((target, state))
        plan.files.append(OwnFile(role, given, source, target, saved, state))

    for role, _owner, _attribute, given, from_scenario in references(scenario):
        of_app = _app_file(given) if from_scenario else None
        if of_app is None and (stays or not from_scenario or Path(given).expanduser().is_absolute()):
            continue
        source = resolve(given, old_dir)
        relative = of_app or PurePath(os.path.normpath(Path(given).expanduser()))
        saved = given if of_app is None else of_app.as_posix()
        if relative.parts and relative.parts[0] == "..":
            if own_root is None or not _inside(source, own_root):
                plan.files.append(OwnFile(role, given, source, None, given, OUTSIDE))
                continue
            relative = PurePath(source.resolve().relative_to(own_root.resolve()))
            saved = relative.as_posix()
        if not source.is_file():
            plan.files.append(OwnFile(role, given, source, None, saved, MISSING))
            continue
        add(role, given, source, new_dir / relative, saved)
        if ".meshes[" in role:
            for file in _read_with(source):
                beside = file.relative_to(source.parent)
                name = (PurePath(saved).parent / beside).as_posix()
                add(f"{role} ({beside.as_posix()})", name, file, (new_dir / relative).parent / beside, name)
    return plan


def copy_files(plan: CopyPlan, overwrite: bool = False) -> list[OwnFile]:
    """Copy the files of ``plan`` into its new folder, making the folders
    they need. A file with a different one at its place is copied only
    when ``overwrite``; else the file there is kept. Returns the files
    copied. Raises :class:`OSError` when a file cannot be written."""
    copied = []
    for item in plan.files:
        if item.state == COPY or (item.state == DIFFERS and overwrite):
            item.target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item.source, item.target)
            copied.append(item)
    return copied


def retarget(scenario, plan: CopyPlan) -> None:
    """Point ``scenario``'s references at the paths the saved scenario
    names (:attr:`CopyPlan.moved`: a template's files under their new
    place)."""
    moved = {f.role: f.saved_reference for f in plan.moved}
    for role, owner, attribute, _given, _from_scenario in list(references(scenario)):
        if role in moved:
            setattr(owner, attribute, moved[role])


def copy_for_save(scenario, old_dir, new_dir) -> tuple[CopyPlan, list[OwnFile]]:
    """For a save without a person to ask (the command line): copy
    ``scenario``'s own files from ``old_dir`` into ``new_dir`` and point
    the scenario at a template's files' new place. Raises
    :class:`FileCopyError`, with nothing copied, when a different file is
    in the way. Returns the plan and the files copied; the plan's
    :meth:`CopyPlan.problems` are the files not copied."""
    plan = plan_copy(scenario, old_dir, new_dir)
    if plan.conflicts:
        names = ", ".join(str(f.target) for f in plan.conflicts)
        raise FileCopyError(f"{names}: a different file is already there. Move it away, or save the scenario in "
                            "another folder; nothing was copied or saved")
    copied = copy_files(plan)
    retarget(scenario, plan)
    return plan, copied
