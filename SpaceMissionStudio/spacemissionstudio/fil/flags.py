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
  -fno-common`` (clang-cl: ``/O2 /Z7 /fp:precise``).
* **Warning profiles**: "embedded" (the default, the strict list of the
  design), "minimal" (``-Wall``, clang-cl ``/W3``) and "none". Warnings as
  errors is an option, off by default.
* **The user's own**: defines, include folders inside the source folder,
  and extra flags.

**Refused flags.** A flag that loads code into the compiler or reads
files outside the snapshot is refused with the reason
(:func:`refusal`): ``-fplugin``, ``-load``, ``-Xclang``, ``-specs``,
response files ``@file``, ``-B``, ``--sysroot``, ``-isystem``, ``-I``
outside the source folder, and ``/analyze:plugin`` of Visual C++.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from ..schema.c_flags import (DEFAULT_PROFILE, DEFAULT_STANDARD, PROFILES, STANDARDS,  # noqa: F401 -- names of this module
                              refusal, stays_inside)

GNU_BASE = ("-O2", "-g", "-ffp-contract=off", "-fno-common")
CLANG_CL_BASE = ("/nologo", "/O2", "/Z7", "/fp:precise")

GNU_WARNINGS = {
    "embedded": ("-Wall", "-Wextra", "-Wpedantic", "-Wshadow", "-Wconversion", "-Wdouble-promotion",
                 "-Wfloat-equal", "-Wcast-align", "-Wstrict-prototypes", "-Wmissing-prototypes", "-Wundef",
                 "-Wvla"),
    "minimal": ("-Wall",),
    "none": (),
}
CLANG_CL_WARNINGS = {"embedded": ("/W4",), "minimal": ("/W3",), "none": ("/W0",)}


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
    # The word size of the build (slice FIL-40): 0 the computer's own, 32 a 32-bit program (zig's x86 or arm
    # target, -m32 for GCC and Clang; MSVC cannot).
    word_bits: int = 0


class FlagError(ValueError):
    """A flag or option that a build refuses; the text says which and why."""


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
        if not stays_inside(folder, source_root):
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
        year = options.standard.removeprefix("gnu").removeprefix("c")  # clang-cl has c11 and c17 only
        flags = [*CLANG_CL_BASE, "/std:c11" if year == "99" else f"/std:c{year}", *CLANG_CL_WARNINGS[options.warnings]]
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
    elif options.word_bits == 32:
        flags.append("-m32")
    flags += [f"-D{d}" for d in options.defines]
    flags += [f"-I{folder}" for folder in include_roots]
    return flags + list(options.extra)


def link_flags(msvc_style: bool, options: FlagOptions, zig_target: str | None = None) -> list[str]:
    """The flags of the link, after the objects."""
    if msvc_style:
        return ["/link", *[f"{name}.lib" for name in options.libraries]]
    flags = ["-target", zig_target, "-static"] if zig_target else ["-m32"] if options.word_bits == 32 else []
    return flags + [f"-l{name}" for name in options.libraries]
