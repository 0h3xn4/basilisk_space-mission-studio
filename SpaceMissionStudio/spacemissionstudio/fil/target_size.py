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
"""The firmware's size on a target (step-time budget, firmware-in-the-loop
slice FIL-41; design section 15.3): the project's own C files compiled,
not linked, for a microcontroller with ``zig cc``, and the sizes of their
sections read from the object files. The app's glue and host are left
out: they do not go on the device.

Only zig compiles for these targets, so the size needs a zig: the one the
user gives, the chosen compiler when it is zig, a ``zig`` on the PATH, or
the installers' own (:func:`.compilers.bundled_zig`). The headers are
musl's, which zig carries, so ``<math.h>`` and ``<string.h>`` work. The
size is of ``-Os`` code: the linker's dead-code removal and the target's
start-up code are not in it.

The fixed-point checks (slice FIL-40, design section 15.3) compile the
same way with ``-Wconversion -Wdouble-promotion``: their findings are a
section of their own. The functions each object calls but does not
define are read from its symbol table; those that do floating point in
software (the target has no FPU for it) or in the C library are listed.
"""
from __future__ import annotations

import re
import shutil
import struct
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

#: Target name: (zig target, CPU). The C library headers are musl's (compile only, no link).
TARGETS = {
    "cortex-m0plus": ("thumb-linux-musleabi", "cortex_m0plus"),
    "cortex-m3": ("thumb-linux-musleabi", "cortex_m3"),
    "cortex-m4": ("thumb-linux-musleabihf", "cortex_m4"),
    "cortex-m7": ("thumb-linux-musleabihf", "cortex_m7"),
    "riscv32": ("riscv32-linux-musl", "baseline_rv32"),
}
DEFAULT_TARGET = "cortex-m4"
FIXED_POINT_TARGET = "cortex-m0plus"  # no FPU: every floating-point operation is a call
FIXED_POINT_FLAGS = ("-Wconversion", "-Wdouble-promotion")
COMPILE_TIMEOUT_S = 300.0  # [s] one file; zig's first use builds its cache

_SHF_WRITE, _SHF_ALLOC, _SHF_EXECINSTR = 0x1, 0x2, 0x4
_SHT_SYMTAB, _SHT_NOBITS = 2, 8
# Software floating point: Arm's run-time ABI (__aeabi_fadd, __aeabi_d2iz, __aeabi_i2f) and the compiler run
# time's names elsewhere (__addsf3, __floatsisf, __fixdfsi, __extendsfdf2).
_SOFT_FLOAT = re.compile(r"^__aeabi_(?:[fd][a-z0-9]+|u?[il]2[fd])$"
                         r"|^__(?:add|sub|mul|div|neg|cmp|eq|ne|lt|le|gt|ge|unord|pow[i])[sdt]f[23]$"
                         r"|^__(?:extend|trunc)[sdth]f[sdth]f2$|^__float(?:un)?[sdt]i[sdth]f$"
                         r"|^__fix(?:uns)?[sdth]f[sdt]i$")
# <math.h>'s functions: each works on floating-point numbers.
_MATH = frozenset(f"{name}{suffix}" for suffix in ("", "f", "l") for name in (
    "sqrt", "cbrt", "hypot", "sin", "cos", "tan", "asin", "acos", "atan", "atan2", "sinh", "cosh", "tanh",
    "exp", "exp2", "expm1", "log", "log2", "log10", "log1p", "pow", "fabs", "floor", "ceil", "round", "lround",
    "trunc", "fmod", "remainder", "fmin", "fmax", "fma", "copysign", "frexp", "ldexp", "modf", "nearbyint",
    "rint", "lrint"))


class TargetSizeError(Exception):
    """The size cannot be measured: no zig, a file that does not compile,
    an object that is not ELF."""


@dataclass
class SectionSizes:
    """Bytes of code (``text``), constants (``rodata``), initialised data
    (``data``) and zeroed data (``bss``)."""

    text: int = 0
    rodata: int = 0
    data: int = 0
    bss: int = 0

    def add(self, other: SectionSizes) -> None:
        self.text += other.text
        self.rodata += other.rodata
        self.data += other.data
        self.bss += other.bss

    @property
    def flash(self) -> int:
        """[B] What goes into flash: code, constants and the initial data."""
        return self.text + self.rodata + self.data

    @property
    def ram(self) -> int:
        """[B] Static RAM: the data and the zeroed data."""
        return self.data + self.bss


@dataclass
class TargetSize:
    """The sizes of each file and their total for one target. With the
    fixed-point checks: their findings, and the floating-point functions
    each file calls ({file: [names]})."""

    target: str
    zig: str
    zig_version: str
    files: dict[str, SectionSizes] = field(default_factory=dict)
    fixed_point: bool = False
    conversions: list = field(default_factory=list)  # [.diagnostics.Finding]
    float_calls: dict[str, list[str]] = field(default_factory=dict)

    @property
    def fixed_point_passed(self) -> bool:
        """No conversion finding and no floating-point call."""
        return not self.conversions and not any(self.float_calls.values())

    def fixed_point_lines(self) -> list[str]:
        """The fixed-point checks for the terminal: the conversions, then the calls."""
        if not self.fixed_point:
            return []
        lines = [f"Conversions ({' '.join(FIXED_POINT_FLAGS)}): {len(self.conversions) or 'none'}"]
        lines += [f"  {f.where()}: {f.text} [{f.flag}]" for f in self.conversions]
        calls = {name: names for name, names in sorted(self.float_calls.items()) if names}
        lines.append(f"Floating point on {self.target}: " + ("none" if not calls else "calls"))
        lines += [f"  {name}: {', '.join(names)}" for name, names in calls.items()]
        return lines

    @property
    def total(self) -> SectionSizes:
        total = SectionSizes()
        for sizes in self.files.values():
            total.add(sizes)
        return total

    def lines(self) -> list[str]:
        """A table for the terminal: one row per file, then the total."""
        rows = [f"{'file':<40} {'text':>9} {'rodata':>9} {'data':>9} {'bss':>9}"]
        for name, s in sorted(self.files.items()) + [("total", self.total)]:
            rows.append(f"{name:<40} {s.text:>9} {s.rodata:>9} {s.data:>9} {s.bss:>9}")
        total = self.total
        rows.append(f"{self.target} (zig {self.zig_version}, -Os, not linked): {total.flash} B of flash, "
                    f"{total.ram} B of static RAM")
        return rows


@dataclass(frozen=True)
class _Section:
    kind: int
    flags: int
    offset: int
    size: int
    link: int


def _sections(data: bytes) -> tuple[bool, str, list[_Section]]:
    """(64 bit, byte order, the section headers) of an ELF object."""
    if data[:4] != b"\x7fELF" or data[4] not in (1, 2) or data[5] not in (1, 2):
        raise TargetSizeError("not an ELF object file")
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"
    shoff, shentsize, shnum = (struct.unpack_from(f"{order}Q", data, 0x28)[0], *struct.unpack_from(
        f"{order}HH", data, 0x3A)) if wide else (struct.unpack_from(f"{order}I", data, 0x20)[0], *struct.unpack_from(
            f"{order}HH", data, 0x2E))
    out = []
    for index in range(shnum):
        at = shoff + index * shentsize
        if wide:
            kind, flags, _, offset, size, link = struct.unpack_from(f"{order}IQQQQI", data, at + 4)
        else:
            kind, flags, _, offset, size, link = struct.unpack_from(f"{order}IIIIII", data, at + 4)
        out.append(_Section(kind, flags, offset, size, link))
    return wide, order, out


def elf_sections(data: bytes) -> SectionSizes:
    """The section sizes of an ELF object (32 or 64 bit, either byte
    order): code is executable, constants are read-only, data is
    writable, and zeroed data takes no bytes in the file."""
    sizes = SectionSizes()
    for section in _sections(data)[2]:
        _count(sizes, section.kind, section.flags, section.size)
    return sizes


def undefined_symbols(data: bytes) -> list[str]:
    """The names an ELF object uses but does not define (sorted, each once)."""
    wide, order, sections = _sections(data)
    names = set()
    entry, layout = (24, f"{order}IBBH") if wide else (16, f"{order}IIIBBH")
    for table in (s for s in sections if s.kind == _SHT_SYMTAB):
        strings = sections[table.link]
        for at in range(table.offset + entry, table.offset + table.size, entry):  # entry 0 is the null symbol
            fields = struct.unpack_from(layout, data, at)
            name_at, index = fields[0], fields[-1]
            if index == 0 and name_at:
                end = data.index(b"\0", strings.offset + name_at)
                names.add(data[strings.offset + name_at:end].decode("ascii", "replace"))
    return sorted(names)


def float_calls(names: Sequence[str]) -> list[str]:
    """The names among ``names`` that do floating point: a software
    floating-point helper or a <math.h> function."""
    return [n for n in names if _SOFT_FLOAT.match(n) or n in _MATH]


def _count(sizes: SectionSizes, kind: int, flags: int, size: int) -> None:
    if not flags & _SHF_ALLOC:
        return
    if kind == _SHT_NOBITS:
        sizes.bss += size
    elif flags & _SHF_EXECINSTR:
        sizes.text += size
    elif flags & _SHF_WRITE:
        sizes.data += size
    else:
        sizes.rodata += size


def find_zig(given: str | None = None, chosen: str = "", which: Callable[[str], str | None] = shutil.which,
             bundled: Callable[[], str | None] | None = None) -> str:
    """The zig to compile with (see the module's text); TargetSizeError when there is none."""
    from .compilers import bundled_zig

    for candidate in (given, chosen if Path(chosen).stem.lower() == "zig" else None, which("zig"),
                      (bundled or bundled_zig)()):
        if candidate:
            return candidate
    raise TargetSizeError("measuring the size on a target needs zig: give it with --zig, or install it "
                          "(https://ziglang.org/download/)")


def compile_command(zig: str, target: str, source: Path, obj: Path, standard: str, defines: Sequence[str],
                    include_dirs: Sequence[Path], fixed_point: bool = False) -> list[str]:
    """One compile of ``source`` into ``obj`` for ``target``; with the
    fixed-point checks' warnings when ``fixed_point``."""
    triple, cpu = TARGETS[target]
    return [zig, "cc", "-target", triple, f"-mcpu={cpu}", "-Os", "-ffunction-sections", "-fdata-sections",
            f"-std={standard}", *(FIXED_POINT_FLAGS if fixed_point else ()), *[f"-D{d}" for d in defines],
            *[f"-I{d}" for d in include_dirs], "-c", str(source), "-o", str(obj)]


def measure(source_folder: Path, sources: Sequence[str], *, target: str = DEFAULT_TARGET, zig: str,
            standard: str = "c99", defines: Sequence[str] = (), include_dirs: Sequence[str] = (),
            extra_files: Sequence[tuple[str, str]] = (), environment: dict | None = None,
            fixed_point: bool = False) -> TargetSize:
    """The size of ``sources`` (relative to ``source_folder``) on
    ``target``. ``extra_files``: (relative path, text) files the sources
    include, such as the interface header, written into a folder that is
    searched for headers too. ``fixed_point``: also run the fixed-point
    checks (see the module's text)."""
    if target not in TARGETS:
        raise TargetSizeError(f"no target {target!r}: one of {', '.join(TARGETS)}")
    from .compilers import _zig_environment

    env = environment if environment is not None else _zig_environment(None)
    result = TargetSize(target, zig, _zig_version(zig, env), fixed_point=fixed_point)
    with tempfile.TemporaryDirectory(prefix="sms-size-") as scratch:
        work = Path(scratch)
        for relative, text in extra_files:
            path = work / "include" / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        generated = sorted({(work / "include" / r).parent for r, _ in extra_files})
        roots = [source_folder / d for d in include_dirs] + generated
        for index, relative in enumerate(sources):
            obj = work / f"{index}.o"
            command = compile_command(zig, target, source_folder / relative, obj, standard, defines, roots,
                                      fixed_point)
            done = subprocess.run(command, capture_output=True, text=True, timeout=COMPILE_TIMEOUT_S,  # noqa: S603
                                  env=env, cwd=source_folder, check=False)
            if done.returncode != 0:
                raise TargetSizeError(f"{relative} does not compile for {target}:\n{done.stderr.strip()}")
            data = obj.read_bytes()
            result.files[relative] = elf_sections(data)
            if fixed_point:
                result.conversions += _conversions(done.stderr, work, source_folder)
                result.float_calls[relative] = float_calls(undefined_symbols(data))
    return result


def _conversions(output: str, work: Path, source_folder: Path) -> list:
    """The findings of the fixed-point checks' warnings: their flags name a
    conversion or a promotion (clang names the narrower flag it fired).
    Their files are named relative to the source folder."""
    from dataclasses import replace

    from .diagnostics import parse

    root = str(source_folder).replace("\\", "/").rstrip("/") + "/"  # the compile names the file as given
    found = parse(output, generated=(str(work / "include").replace("\\", "/"),))
    return [replace(f, file=f.file.removeprefix(root)) for f in found
            if f.severity == "warning" and not f.generated
            and any(word in f.flag for word in ("conversion", "promotion", "shorten"))]


def _zig_version(zig: str, env: dict) -> str:
    try:
        done = subprocess.run([zig, "version"], capture_output=True, text=True, timeout=60.0, env=env,  # noqa: S603
                              check=False)
    except OSError as exc:
        raise TargetSizeError(f"{zig} cannot be started: {exc}") from None
    if done.returncode != 0:
        raise TargetSizeError(f"{zig} is not a working zig: {done.stderr.strip()}")
    return done.stdout.strip()
