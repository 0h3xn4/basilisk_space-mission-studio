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

A project with the interface ``control_law`` holds the user's
``control_law.c`` only (decision CTL-9): the app writes the rest of the
spacecraft's flight software into the snapshot (``fsw_export.own_law``),
and builds :data:`LAW_PROGRAM` from both.

The program serves the SIL contract like an export's: the SIL runner
(``sil --binary``) runs it as it is.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from ..schema import firmware as firmware_schema
from ..fsw_export.sources import APP_MODULES
from .build import BuildResult, BuildSpec, Target, build
from .codegen import GENERATED_FOLDER
from .project import ProjectError, builds_root, flag_options, selected_sources
from .recipe import Recipe, with_recipe

PROGRAM = "fsw_adapter_host"
LAW_PROGRAM = "fsw_control_law_host"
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


def program_of(project) -> str:
    """The name of the project's program."""
    return LAW_PROGRAM if project.is_control_law() else PROGRAM


def check_project(project) -> None:
    """Refuses what the attitude build cannot honour (decision FA8-1)."""
    if not project.is_attitude():
        raise ProjectError(f"project {project.id!r} is a device firmware, not the attitude flight software")
    entry = project.source.entry
    if (entry.init or entry.reset or entry.step) and project.is_control_law():
        raise ProjectError(f"project {project.id!r}: a control law defines control_law_init and control_law_step "
                           "(control_law.h): leave source.entry empty")
    if entry.init or entry.reset or entry.step:
        raise ProjectError(f"project {project.id!r}: the attitude flight software defines fsw_init, fsw_reset and "
                           "fsw_step itself, as the export's adapter/fsw_adapter.c does: leave source.entry empty")


def spec(project, scenario_path: str | Path | None, capture) -> BuildSpec:
    """The build of the project's program from its sources and the app's
    part, generated from ``capture``: the adapter, or the flight software
    around the control law."""
    from ..sil.contract import CONTRACT_VERSION

    check_project(project)
    folder = firmware_schema.source_folder(project, scenario_path)
    recipe = Recipe.of(project.source)
    own = selected_sources(folder, project.source) if recipe is None else []
    part, sources = _app_part(project, capture)
    files = tuple((_flat(path), text) for path, text in part.items())
    windows = sys.platform == "win32"
    law = project.is_control_law()
    target = Target(program_of(project), tuple(own) + tuple(_flat(p) for p in sources),
                    defines=(_WINDOWS if windows else _POSIX) + (("FSW_HAVE_BSK_LOG",) if law else ()),
                    include_dirs=(FOLDER, f"{FOLDER}/{APP_MODULES}") if law else (FOLDER,), probe=("info",))
    options = flag_options(project.source)
    if windows:
        options = replace(options, libraries=(*options.libraries, "ws2_32"))
    built = BuildSpec(folder, (target,), options, generated=(f"{FOLDER}/",),
                      interface={"name": "SIL contract", "kind": project.interface.kind, "version": CONTRACT_VERSION},
                      extra_files=files, as_export=(f"{FOLDER}/",) if law else ())
    return with_recipe(built, recipe) if recipe is not None else built


def _app_part(project, capture) -> tuple[dict[str, str], tuple[str, ...]]:
    """The files that the app adds, and its C files among them."""
    if project.is_control_law():
        from ..fsw_export.own_law import OwnLawError, law_part

        try:
            part = law_part(capture)
        except OwnLawError as exc:
            raise ProjectError(str(exc)) from None
        return part, tuple(path for path in part if path.endswith(".c"))
    from ..fsw_export.generate import ADAPTER_PART_SOURCES, adapter_part

    return adapter_part(capture), ADAPTER_PART_SOURCES


def build_attitude(scenario, project, scenario_path: str | Path | None, compiler, *,
                   expect: dict[str, str] | None = None, root: Path | None = None, capture=None,
                   progress: Callable[[str, float], None] | None = None,
                   cancelled: Callable[[], bool] | None = None, run_commands: bool = False) -> BuildResult:
    """Build the project's program (``capture``: the ports, or
    None to capture them now). With ``expect``, the build stops before it
    compiles when the snapshot's sources differ from it. ``run_commands`` as
    :func:`.project.build_project`'s."""
    check_project(project)
    if capture is None:
        capture = ports(scenario, project.spacecraft)
    return build(spec(project, scenario_path, capture), compiler, root or builds_root(project, scenario_path),
                 progress=progress, cancelled=cancelled, expected_sources=expect, run_commands=run_commands)
