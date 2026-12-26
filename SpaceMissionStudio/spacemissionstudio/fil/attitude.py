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
"""Your own attitude flight software, built in the app (slice FIL-08,
decisions FA8-1 to FA8-6).

A project with the interface ``attitude_fsw`` holds the user's version of
the export's ``adapter/fsw_adapter.c`` (ADAPTER_GUIDE.md): it defines
``fsw_init``, ``fsw_reset``, ``fsw_step``, ``fsw_spacecraft_name``,
``fsw_config_digest`` and ``fsw_rate_ns``, and reads and writes the
adapter's payload structs. The app

1. captures the spacecraft's flight-software ports from the scenario
   (:func:`ports`, a short Basilisk run as the export does);
2. writes the adapter part of the export (``fsw_export.generate.
   adapter_part``) into the build's snapshot under :data:`FOLDER`, never
   into the user's folder;
3. builds ``fsw_adapter_host`` from it and the user's ``.c`` files, in the
   project's own builds folder, with the probe ``info``.

The program serves the SIL contract like an export's: the SIL runner
(``sil --binary``) runs it as it is.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from ..schema import firmware as firmware_schema
from .build import BuildResult, BuildSpec, Target, build
from .codegen import GENERATED_FOLDER
from .project import ProjectError, builds_root, flag_options, selected_sources
from .recipe import Recipe, with_recipe

PROGRAM = "fsw_adapter_host"
#: Where the adapter part goes in the snapshot (the device builds' folder: a user file there is refused).
FOLDER = GENERATED_FOLDER
#: Flight-software steps the port capture records: the build needs the ports, not a trace (decision FA8-2).
CAPTURE_STEPS = 2
#: POSIX's clock_gettime and the sockets for the harness, with M_PI for Basilisk-style code (decision FA8-3).
_POSIX = ("_DEFAULT_SOURCE",)
_WINDOWS = ("_CRT_SECURE_NO_WARNINGS", "_USE_MATH_DEFINES")


def ports(scenario, spacecraft_name: str):
    """The spacecraft's flight-software ports, layouts and constants
    (:class:`..fsw_export.model.FswCapture`); needs Basilisk."""
    from ..fsw_export.capture import CaptureError, capture

    try:
        return capture(scenario, spacecraft_name, steps=CAPTURE_STEPS)
    except CaptureError as exc:
        raise ProjectError(f"{spacecraft_name}'s flight software has no ports to build against: {exc}") from None


def _flat(path: str) -> str:
    """An export-relative path of the adapter part, under :data:`FOLDER`:
    the generated, adapter and host files side by side, the Basilisk
    headers at their own paths (``architecture/...``)."""
    head, _, rest = path.partition("/")
    return f"{FOLDER}/{rest}" if head in ("generated", "adapter", "host", "basilisk") else f"{FOLDER}/{path}"


def check_project(project) -> None:
    """Refuses what the attitude build cannot honour (decision FA8-1)."""
    if not project.is_attitude():
        raise ProjectError(f"project {project.id!r} is a device firmware, not the attitude flight software")
    entry = project.source.entry
    if entry.init or entry.reset or entry.step:
        raise ProjectError(f"project {project.id!r}: the attitude flight software defines fsw_init, fsw_reset and "
                           "fsw_step itself, as the export's adapter/fsw_adapter.c does: leave source.entry empty")


def spec(project, scenario_path: str | Path | None, capture) -> BuildSpec:
    """The build of ``fsw_adapter_host`` from the project's sources and the
    adapter part generated from ``capture``."""
    from ..fsw_export.generate import ADAPTER_PART_SOURCES, adapter_part
    from ..sil.contract import CONTRACT_VERSION

    check_project(project)
    folder = firmware_schema.source_folder(project, scenario_path)
    recipe = Recipe.of(project.source)
    own = selected_sources(folder, project.source) if recipe is None else []
    files = tuple((_flat(path), text) for path, text in adapter_part(capture).items())
    windows = sys.platform == "win32"
    target = Target(PROGRAM, tuple(own) + tuple(_flat(p) for p in ADAPTER_PART_SOURCES),
                    defines=_WINDOWS if windows else _POSIX, include_dirs=(FOLDER,), probe=("info",))
    options = flag_options(project.source)
    if windows:
        options = replace(options, libraries=(*options.libraries, "ws2_32"))
    built = BuildSpec(folder, (target,), options, generated=(f"{FOLDER}/",),
                      interface={"name": "SIL contract", "kind": firmware_schema.ATTITUDE_FSW,
                                 "version": CONTRACT_VERSION},
                      extra_files=files)
    return with_recipe(built, recipe) if recipe is not None else built


def build_attitude(scenario, project, scenario_path: str | Path | None, compiler, *,
                   expect: dict[str, str] | None = None, root: Path | None = None, capture=None,
                   progress: Callable[[str, float], None] | None = None,
                   cancelled: Callable[[], bool] | None = None, run_commands: bool = False) -> BuildResult:
    """Build the project's ``fsw_adapter_host`` (``capture``: the ports, or
    None to capture them now). With ``expect``, the build stops before it
    compiles when the snapshot's sources differ from it. ``run_commands`` as
    :func:`.project.build_project`'s."""
    check_project(project)
    if capture is None:
        capture = ports(scenario, project.spacecraft)
    return build(spec(project, scenario_path, capture), compiler, root or builds_root(project, scenario_path),
                 progress=progress, cancelled=cancelled, expected_sources=expect, run_commands=run_commands)
