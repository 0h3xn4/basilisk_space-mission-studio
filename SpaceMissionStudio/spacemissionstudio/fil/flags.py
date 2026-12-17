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

"""The compiler flags of a firmware-in-the-loop build (slice FIL-04;
design ``docs/developer/firmware-in-the-loop-design.md`` section 11.3).

* **Base flags**, always: the C standard, ``-O2 -g -ffp-contract=off
  -fno-common`` (MSVC: ``/O2 /Z7 /fp:precise``).
* **Warning profiles**: "embedded" (the default, the strict list of the
  design), "minimal" (``-Wall``, MSVC ``/W3``) and "none". Warnings as
  errors is an option, off by default.
* **The user's own**: defines, include folders inside the source folder,
  and extra flags.

**Refused flags.** A flag that loads code into the compiler or reads
files outside the snapshot is refused with the reason
(:func:`refusal`): ``-fplugin``, ``-load``, ``-Xclang``, ``-specs``,
response files ``@file``, ``-B``, ``--sysroot``, ``-isystem``, ``-I``
outside the source folder, and MSVC's ``/analyze:plugin``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath, PureWindowsPath

#: The C standards a build may ask for. The "gnu" ones keep the compiler's extensions (``M_PI``), as the exported
#: flight software's CMakeLists.txt does (``CMAKE_C_EXTENSIONS ON``); MSVC has no such mode and takes the plain one.
STANDARDS = ("c99", "c11", "c17", "gnu99", "gnu11", "gnu17")
DEFAULT_STANDARD = "c11"

#: The warning profiles of design section 11.3.
PROFILES = ("embedded", "minimal", "none")
DEFAULT_PROFILE = "embedded"

GNU_BASE = ("-O2", "-g", "-ffp-contract=off", "-fno-common")
MSVC_BASE = ("/nologo", "/O2", "/Z7", "/fp:precise")

GNU_WARNINGS = {
    "embedded": ("-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wdouble-promotion",
                 "-Wfloat-equal", "-Wcast-align", "-Wstrict-prototypes", "-Wmissing-prototypes", "-Wundef",
                 "-Wvla"),
    "minimal": ("-Wall",),
    "none": (),
}
MSVC_WARNINGS = {"embedded": ("/W4",), "minimal": ("/W3",), "none": ("/W0",)}

#: Flag prefixes refused on every compiler, and why (design section 11.3).
_REFUSED_PREFIXES = (
    ("-fplugin", "it loads a plugin into the compiler"),
    ("-load", "it loads a plugin into the compiler"),
    ("-Xclang", "it passes options straight to the compiler's core, past these checks"),
    ("-specs", "it reads a specs file that can change every step of the build"),
    ("--specs", "it reads a specs file that can change every step of the build"),
    ("-B", "it makes the compiler run programs from another folder"),
    ("--sysroot", "it reads headers and libraries from another folder"),
    ("-isysroot", "it reads headers and libraries from another folder"),
    ("-isystem", "it reads headers from outside the source folder"),
    ("-iquote", "it reads headers from outside the source folder"),
    ("-idirafter", "it reads headers from outside the source folder"),
    ("-imacros", "it reads a file from outside the snapshot"),
    ("-include", "it reads a file from outside the snapshot"),
    ("/analyze:plugin", "it loads a plugin into the compiler"),
    ("-fprofile-use", "it reads a file from outside the snapshot"),
    ("-o", "the build names its own output files"),
)


@dataclass(frozen=True)
class FlagOptions:
    """What a build asks for, beyond the base flags."""

    standard: str = DEFAULT_STANDARD
    warnings: str = DEFAULT_PROFILE
    warnings_as_errors: bool = False
    defines: tuple[str, ...] = ()  # "NAME" or "NAME=value"
    include_dirs: tuple[str, ...] = ()  # relative to the source folder
    extra: tuple[str, ...] = ()  # the user's own flags, each checked by refusal()
    libraries: tuple[str, ...] = field(default_factory=tuple)  # "m", "ws2_32": linked as -l<name> or <name>.lib


class FlagError(ValueError):
    """A flag or option that a build refuses; the text says which and why."""


def _inside(path_text: str, source_root: Path | None) -> bool:
    """``path_text`` (relative to the source folder, or absolute) stays in
    the source folder."""
    pure = PureWindowsPath(path_text) if "\\" in path_text else PurePosixPath(path_text)
    if pure.is_absolute() or pure.anchor:
        if source_root is None:
            return False
        try:
            return Path(path_text).resolve().is_relative_to(source_root.resolve())
        except OSError:
            return False
    if ".." in pure.parts:
        if source_root is None:
            return False
        return (source_root / path_text).resolve().is_relative_to(source_root.resolve())
    return True


def refusal(flag: str, source_root: Path | None = None) -> str:
    """Why the build refuses ``flag``, or "" when it may be used."""
    text = flag.strip()
    if not text:
        return ""
    if text.startswith("@"):
        return f"{text}: a response file is refused: it reads flags from a file outside these checks"
    for prefix, why in _REFUSED_PREFIXES:
        if text.startswith(prefix):
            return f"{text}: refused, {why}"
    for prefix in ("-I", "/I"):
        if text.startswith(prefix) and len(text) > len(prefix):
            folder = text[len(prefix):]
            if not _inside(folder, source_root):
                return f"{text}: refused, the include folder is outside the source folder"
            return ""
        if text == prefix:
            return f"{text}: give the folder in the same word (-Ifolder), or use the include folders option"
    if text.lower().startswith("/fe") or text.lower().startswith("/fo"):
        return f"{text}: refused, the build names its own output files"
    return ""


def check(options: FlagOptions, source_root: Path | None = None) -> None:
    """:class:`FlagError` for the first option the build refuses."""
    if options.standard not in STANDARDS:
        raise FlagError(f"the C standard {options.standard!r} is not one of {', '.join(STANDARDS)}")
    if options.warnings not in PROFILES:
        raise FlagError(f"the warning profile {options.warnings!r} is not one of {', '.join(PROFILES)}")
    for flag in options.extra:
        why = refusal(flag, source_root)
        if why:
            raise FlagError(why)
    for folder in options.include_dirs:
        if not _inside(folder, source_root):
            raise FlagError(f"the include folder {folder} is outside the source folder")
    for define in options.defines:
        name = define.split("=", 1)[0]
        if not name or not (name[0].isalpha() or name[0] == "_") or not all(c.isalnum() or c == "_" for c in name):
            raise FlagError(f"the define {define!r} is not NAME or NAME=value")


def compile_flags(msvc_style: bool, options: FlagOptions, include_roots: Sequence[Path] = (),
                  zig_target: str | None = None) -> list[str]:
    """The flags of one compile, before the source file and its output:
    the base, the warnings, the defines and the include folders
    (``include_roots``: absolute folders, the snapshot's)."""
    if msvc_style:
        standard = options.standard.removeprefix("gnu")
        flags = [*MSVC_BASE, "/std:c11" if standard == "c99" else f"/std:{standard}", *MSVC_WARNINGS[options.warnings]]
        if options.warnings_as_errors:
            flags.append("/WX")
        flags += [f"/D{d}" for d in options.defines]
        flags += [f"/I{folder}" for folder in include_roots]
        return flags + list(options.extra)
    flags = [f"-std={options.standard}", *GNU_BASE, *GNU_WARNINGS[options.warnings]]
    if options.warnings_as_errors:
        flags.append("-Werror")
    if zig_target:
        flags += ["-target", zig_target]
    flags += [f"-D{d}" for d in options.defines]
    flags += [f"-I{folder}" for folder in include_roots]
    return flags + list(options.extra)


def link_flags(msvc_style: bool, options: FlagOptions, zig_target: str | None = None) -> list[str]:
    """The flags of the link, after the objects."""
    if msvc_style:
        return ["/link", *[f"{name}.lib" for name in options.libraries]]
    flags = ["-target", zig_target, "-static"] if zig_target else []
    return flags + [f"-l{name}" for name in options.libraries]
