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

"""The C build flags a saved firmware source may ask for (slice FIL-11,
decision FWS-10): the C standards, the warning profiles and the flags a
build refuses. They sit in the bottom layer so that checking a scenario
needs no build code; :mod:`spacemissionstudio.fil.flags` builds on them.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath, PureWindowsPath

#: The C standards a build may ask for. The "gnu" ones keep the compiler's extensions (``M_PI``), as the exported
#: flight software's CMakeLists.txt does (``CMAKE_C_EXTENSIONS ON``); MSVC has no such mode and takes the plain one.
STANDARDS = ("c99", "c11", "c17", "gnu99", "gnu11", "gnu17")
DEFAULT_STANDARD = "c11"

#: The warning profiles of design section 11.3.
PROFILES = ("embedded", "minimal", "none")
DEFAULT_PROFILE = "embedded"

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


def stays_inside(path_text: str, source_root: Path | None) -> bool:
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
            if not stays_inside(folder, source_root):
                return f"{text}: refused, the include folder is outside the source folder"
            return ""
        if text == prefix:
            return f"{text}: give the folder in the same word (-Ifolder), or use the include folders option"
    if text.lower().startswith("/fe") or text.lower().startswith("/fo"):
        return f"{text}: refused, the build names its own output files"
    return ""
