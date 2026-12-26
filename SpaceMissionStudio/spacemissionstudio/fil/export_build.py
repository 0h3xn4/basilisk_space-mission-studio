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

"""Build an exported flight software in the app (slice SW-06, review
FSW-UX-02), with the firmware-in-the-loop pipeline (:mod:`.build`).

:func:`export_spec` reads the export's folder and gives the two programs
its ``CMakeLists.txt`` builds:

* ``fsw_host``: the exported modules (``basilisk/``, ``generated/``) with
  the host and the SIL harness;
* ``fsw_adapter_host``: the adapter (every ``.c`` file under
  ``adapter/``, so the user's own files there are built too) with the
  same host and harness.

The flags follow the export's CMake project: C99 with the compiler's
extensions (``M_PI``), the "minimal" warnings (the Basilisk modules are
vendored as they are), ``_USE_MATH_DEFINES`` with MSVC, ``m`` and, on
Windows, ``ws2_32``. Each program must answer ``info``.

The builds of an export live in the app's data folder
(:func:`builds_folder`), never in the export: ``latest.json`` there names
the newest successful build, and :func:`latest_programs` gives its
programs once their SHA-256 still matches the record (the SIL form takes
the program from there, not from a path guess).
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Callable
from pathlib import Path

from ..hashing import file_sha256
from .build import BuildError, BuildResult, BuildSpec, Target, build, folder_name, read_record
from .compilers import Compiler, data_dir
from .flags import FlagOptions

PROGRAMS = ("fsw_host", "fsw_adapter_host")
LATEST_NAME = "latest.json"
_SUPPORT = ("generated/fsw_compare.c", "generated/fsw_trace.c", "generated/fsw_leaves.c",
            "generated/fsw_transport_socket.c")
_HOST = ("host/fsw_host.c", "generated/fsw_sil.c")
# The pipe link (slice FIL-06): in exports written since then; an older export builds without it.
_OPTIONAL_SUPPORT = ("generated/fsw_transport_pipe.c",)
GENERATED = ("generated/", "basilisk/", "host/")  # written by the export: a finding there is the app's


def builds_folder(export_folder: Path) -> Path:
    """Where the app's builds of ``export_folder`` go:
    ``~/.spacemissionstudio/fil/exports/<hash of its path>/``."""
    digest = hashlib.sha256(str(export_folder.resolve()).encode("utf-8")).hexdigest()[:16]
    return data_dir() / "exports" / digest


def _sources(folder: Path, pattern: str) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.glob(pattern) if p.is_file())


def export_spec(export_folder: Path, adapter: bool = True) -> BuildSpec:
    """The build of an export's ``fsw_host`` (and ``fsw_adapter_host``)."""
    folder = export_folder.resolve()
    if not (folder / "manifest.json").is_file():
        raise BuildError(f"{export_folder} holds no flight-software export (no manifest.json): export it first")
    missing = [p for p in _SUPPORT + _HOST if not (folder / p).is_file()]
    if missing:
        raise BuildError(f"the export in {export_folder} is incomplete ({missing[0]} is missing): export it again")
    library = [p for p in _sources(folder, "basilisk/**/*.c") + _sources(folder, "generated/**/*.c")
               if p not in _SUPPORT and p not in _HOST and p not in _OPTIONAL_SUPPORT]
    support = list(_SUPPORT) + [p for p in _OPTIONAL_SUPPORT if (folder / p).is_file()]
    targets = [Target("fsw_host", tuple(support + library + list(_HOST)), defines=("FSW_HAVE_BSK_LOG",),
                      include_dirs=("basilisk", "generated"), probe=("info",))]
    if adapter:
        own = _sources(folder, "adapter/**/*.c")
        if own:
            targets.append(Target("fsw_adapter_host", tuple(support + own + list(_HOST)),
                                  include_dirs=("adapter", "basilisk", "generated"), probe=("info",)))
    windows = sys.platform == "win32"
    options = FlagOptions(standard="gnu99", warnings="minimal",
                          defines=("_USE_MATH_DEFINES", "_CRT_SECURE_NO_WARNINGS") if windows else (),
                          libraries=("ws2_32",) if windows else ("m",))
    from ..sil.contract import CONTRACT_VERSION

    return BuildSpec(folder, tuple(targets), options, generated=GENERATED,
                     interface={"name": "SIL contract", "version": CONTRACT_VERSION})


def build_export(export_folder: Path, compiler: Compiler, *, progress: Callable[[str, float], None] | None = None,
                 cancelled: Callable[[], bool] | None = None) -> BuildResult:
    """Build the export with ``compiler``; on success ``latest.json`` names
    the build."""
    root = builds_folder(export_folder)
    result = build(export_spec(export_folder), compiler, root / "builds", progress=progress, cancelled=cancelled)
    if result.succeeded:
        (root / LATEST_NAME).write_text(json.dumps({"build_key": result.key, "export": str(export_folder.resolve())},
                                                   indent=1) + "\n", encoding="utf-8")
    return result


def latest_record(export_folder: Path | None) -> tuple[Path, dict] | None:
    """The folder and record of the newest successful app build of the
    export, or None."""
    if export_folder is None:
        return None
    root = builds_folder(export_folder)
    try:
        key = json.loads((root / LATEST_NAME).read_text(encoding="utf-8"))["build_key"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    folder = root / "builds" / folder_name(str(key))
    record = read_record(folder)
    if record is None or not record.get("succeeded") or record.get("build_key") != key:
        return None
    return folder, record


def latest_programs(export_folder: Path | None) -> dict[str, Path]:
    """The programs of the newest app build of the export whose SHA-256
    still matches its record (``{"fsw_host": path, ...}``); empty without one."""
    found = latest_record(export_folder)
    if found is None:
        return {}
    folder, record = found
    programs = {}
    for name, entry in record.get("programs", {}).items():
        path = folder / entry.get("path", "")
        if path.is_file() and file_sha256(path) == entry.get("sha256"):
            programs[name] = path
    return programs
