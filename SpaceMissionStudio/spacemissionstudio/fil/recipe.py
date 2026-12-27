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
"""A firmware project built by its own build system (FSW review slice
SW-20): the project's ``source.build`` names the commands (Make, CMake, a
script) and the program they make.

The commands come from a scenario file, which can be someone else's, and
they run with the user's rights. So they run only after the user has
agreed to them (:func:`agreed`): to exactly these commands, for exactly
this folder, on this computer. The agreement is kept in the app's data
folder (:func:`agreements_path`), never in the scenario. A changed command
or another folder needs a new agreement. :func:`..fil.build.build` refuses
without one, whoever calls it.

What a build gets:

* a copy of the source folder (the build's snapshot) as its working
  folder, so the user's folder is never written to;
* the app's own files in that copy, and two lists of them for the build
  system (:func:`source_lists`): ``sms_firmware.cmake`` and
  ``sms_firmware.mk``;
* ``SMS_FIRMWARE_DIR``, the folder of those files, and ``CC``, the
  compiler of Settings › Firmware, unless the user's environment has one.

Each command is started without a shell: no pipes, no ``&&``, no ``*``.
A project that needs them names a script of its own.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import sys
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from . import compilers

CMAKE_LIST = "sms_firmware.cmake"
MAKE_LIST = "sms_firmware.mk"
FOLDER_VARIABLE = "SMS_FIRMWARE_DIR"
COMMAND_TIMEOUT_S = 900.0  # [s] one command of the project's own build


@dataclass(frozen=True)
class Recipe:
    """The project's own build: its ``commands``, in order, and the
    ``program`` they make, relative to the source folder."""

    commands: tuple[str, ...]
    program: str

    @classmethod
    def of(cls, source) -> Recipe | None:
        """``source``'s (a ``schema.firmware.SourceConfig``) own build, or None."""
        build = source.build
        return cls(tuple(build.commands), build.program) if build is not None else None

    def arguments(self) -> list[list[str]]:
        """Each command as its list of arguments."""
        return [shlex.split(command) for command in self.commands]


# ---- the agreement -------------------------------------------------------------------------------------------

def agreements_path() -> Path:
    return compilers.data_dir() / "build-commands.json"


def _identity(recipe: Recipe, folder: Path) -> str:
    data = [str(Path(folder).resolve()), list(recipe.commands), recipe.program]
    return hashlib.sha256(json.dumps(data).encode("utf-8")).hexdigest()


def _agreements() -> dict:
    try:
        data = json.loads(agreements_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def agreed(recipe: Recipe, folder: Path) -> bool:
    """The user agreed on this computer to exactly these commands for this folder."""
    return _identity(recipe, folder) in _agreements()


def agree(recipe: Recipe, folder: Path) -> None:
    """Keep the user's agreement. Only the app's question to the user calls this."""
    kept = _agreements()
    kept[_identity(recipe, folder)] = {
        "folder": str(Path(folder).resolve()), "commands": list(recipe.commands), "program": recipe.program,
        "agreed_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
    path = agreements_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def forget(recipe: Recipe, folder: Path) -> None:
    """Take the agreement back."""
    kept = _agreements()
    if kept.pop(_identity(recipe, folder), None) is not None:
        agreements_path().write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n", encoding="utf-8")


# ---- the app's files for the build system --------------------------------------------------------------------

def source_lists(folder: str, sources: Sequence[str], defines: Sequence[str], include_dirs: Sequence[str],
                 libraries: Sequence[str]) -> tuple[tuple[str, str], ...]:
    """The app's files as a CMake file and a Makefile fragment, in
    ``folder``; every path relative to the source folder. Both set
    ``SMS_SOURCES``, ``SMS_INCLUDE_DIRS``, ``SMS_DEFINES`` and
    ``SMS_LIBRARIES``."""
    up = "${CMAKE_CURRENT_LIST_DIR}/" + "/".join(".." for _ in Path(folder).parts)
    note = "Written by SpaceMissionStudio for each build."
    cmake = [f"# {note}"]
    for name, values in (("SOURCES", [f"{up}/{s}" for s in sources]),
                         ("INCLUDE_DIRS", [f"{up}/{d}" for d in include_dirs]), ("DEFINES", defines),
                         ("LIBRARIES", libraries)):
        cmake.append(f"set(SMS_{name}" + "".join(f'\n    "{v}"' for v in values) + ")")
    make = [f"# {note}", f"SMS_SOURCES = {' '.join(sources)}", f"SMS_INCLUDE_DIRS = {' '.join(include_dirs)}",
            f"SMS_DEFINES = {' '.join(defines)}", f"SMS_LIBRARIES = {' '.join(libraries)}",
            "SMS_CPPFLAGS = $(addprefix -I,$(SMS_INCLUDE_DIRS)) $(addprefix -D,$(SMS_DEFINES))",
            "SMS_LDLIBS = $(addprefix -l,$(SMS_LIBRARIES))"]
    return ((f"{folder}/{CMAKE_LIST}", "\n".join(cmake) + "\n"), (f"{folder}/{MAKE_LIST}", "\n".join(make) + "\n"))


def with_recipe(spec, recipe: Recipe):
    """``spec`` (a :class:`.build.BuildSpec` of the app's own files) built by
    the project's own commands: the two lists go beside those files."""
    target, folder = spec.targets[0], spec.generated[0].rstrip("/")
    lists = source_lists(folder, target.sources, target.defines, target.include_dirs, spec.options.libraries)
    return replace(spec, recipe=recipe, extra_files=spec.extra_files + lists)


# ---- running it ----------------------------------------------------------------------------------------------

def environment(base: dict | None, compiler, source_root: Path, generated: str) -> dict:
    env = dict(base if base is not None else os.environ)
    env[FOLDER_VARIABLE] = str(source_root / generated)
    if not compiler.msvc_style:
        env.setdefault("CC", " ".join(compiler.command))
    return env


def command_line(arguments: Sequence[str], source_root: Path, env: dict) -> list[str]:
    """``arguments`` with the program's whole path: one of the source
    folder's own, else the one on the search path."""
    name = arguments[0]
    own = source_root / name
    if "/" in name and own.is_file():
        return [str(own), *arguments[1:]]
    found = shutil.which(name, path=env.get("PATH"))
    return [found or name, *arguments[1:]]


def made_program(recipe: Recipe, source_root: Path) -> Path | None:
    """The program the commands made, or None (on Windows also with ``.exe``)."""
    names = [recipe.program] + ([recipe.program + ".exe"] if sys.platform == "win32" else [])
    for name in names:
        path = (source_root / name).resolve()
        if path.is_file() and path.is_relative_to(source_root.resolve()):
            return path
    return None
