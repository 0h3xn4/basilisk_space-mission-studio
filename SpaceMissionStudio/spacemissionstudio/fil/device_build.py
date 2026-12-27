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
"""The build of a device firmware (slices FIL-12 and FIL-15): the user's
C files, and the files the app writes into the snapshot under
:data:`.codegen.GENERATED_FOLDER` (the interface header, the glue, the
host and the harness of the flight-software export), linked into
``fil_host``. The probe runs ``fil_host info``.

The user's folder is never written to (decision FIL-7).
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from . import codegen
from .build import BuildSpec, Target
from .codegen import EntryPoints
from .flags import FlagOptions
from .interfaces import Interface
from .recipe import Recipe, with_recipe

#: POSIX's clock_gettime for the harness's step timer (fsw_sil.c), on Linux and macOS.
_POSIX = ("_POSIX_C_SOURCE=200809L",)


def device_spec(source_folder: Path, interface: Interface, sources: Sequence[str], *,
                entry: EntryPoints | None = None, rate_ns: int | None = None, device: str = "device",
                options: FlagOptions | None = None, include_dirs: Sequence[str] = (),
                recipe: Recipe | None = None) -> BuildSpec:
    """The build of ``fil_host`` from ``sources`` (paths relative to
    ``source_folder``) for ``interface``. With ``recipe``, the project's own
    build system makes it from its sources and the app's files."""
    folder = codegen.GENERATED_FOLDER
    defines = ("_CRT_SECURE_NO_WARNINGS",) if sys.platform == "win32" else _POSIX
    target = Target(codegen.HOST_PROGRAM, tuple(sources) + codegen.device_sources(interface, folder),
                    defines=defines, include_dirs=(folder, *include_dirs), probe=("info",))
    files = tuple(codegen.device_files(interface, entry, rate_ns, device, folder))
    spec = BuildSpec(Path(source_folder), (target,), options or FlagOptions(), generated=(f"{folder}/",),
                     interface={"name": interface.title, "kind": interface.kind, "version": interface.version},
                     extra_files=files)
    return with_recipe(spec, recipe) if recipe is not None else spec
