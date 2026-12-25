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
"""
from __future__ import annotations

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
COMPILE_TIMEOUT_S = 300.0  # [s] one file; zig's first use builds its cache

_SHF_WRITE, _SHF_ALLOC, _SHF_EXECINSTR = 0x1, 0x2, 0x4
_SHT_NOBITS = 8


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
    """The sizes of each file and their total for one target."""

    target: str
    zig: str
    zig_version: str
    files: dict[str, SectionSizes] = field(default_factory=dict)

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


def elf_sections(data: bytes) -> SectionSizes:
    """The section sizes of an ELF object (32 or 64 bit, either byte
    order): code is executable, constants are read-only, data is
    writable, and zeroed data takes no bytes in the file."""
    if data[:4] != b"\x7fELF" or data[4] not in (1, 2) or data[5] not in (1, 2):
        raise TargetSizeError("not an ELF object file")
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"
    shoff, shentsize, shnum = (struct.unpack_from(f"{order}Q", data, 0x28)[0], *struct.unpack_from(
        f"{order}HH", data, 0x3A)) if wide else (struct.unpack_from(f"{order}I", data, 0x20)[0], *struct.unpack_from(
            f"{order}HH", data, 0x2E))
    sizes = SectionSizes()
    for index in range(shnum):
        at = shoff + index * shentsize
        if wide:
            kind, flags = struct.unpack_from(f"{order}IQ", data, at + 4)
            size = struct.unpack_from(f"{order}Q", data, at + 32)[0]
        else:
            kind, flags = struct.unpack_from(f"{order}II", data, at + 4)
            size = struct.unpack_from(f"{order}I", data, at + 20)[0]
        _count(sizes, kind, flags, size)
    return sizes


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
                    include_dirs: Sequence[Path]) -> list[str]:
    """One compile of ``source`` into ``obj`` for ``target``."""
    triple, cpu = TARGETS[target]
    return [zig, "cc", "-target", triple, f"-mcpu={cpu}", "-Os", "-ffunction-sections", "-fdata-sections",
            f"-std={standard}", *[f"-D{d}" for d in defines], *[f"-I{d}" for d in include_dirs],
            "-c", str(source), "-o", str(obj)]


def measure(source_folder: Path, sources: Sequence[str], *, target: str = DEFAULT_TARGET, zig: str,
            standard: str = "c99", defines: Sequence[str] = (), include_dirs: Sequence[str] = (),
            extra_files: Sequence[tuple[str, str]] = (), environment: dict | None = None) -> TargetSize:
    """The size of ``sources`` (relative to ``source_folder``) on
    ``target``. ``extra_files``: (relative path, text) files the sources
    include, such as the interface header, written into a folder that is
    searched for headers too."""
    if target not in TARGETS:
        raise TargetSizeError(f"no target {target!r}: one of {', '.join(TARGETS)}")
    from .compilers import _zig_environment

    env = environment if environment is not None else _zig_environment(None)
    result = TargetSize(target, zig, _zig_version(zig, env))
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
            command = compile_command(zig, target, source_folder / relative, obj, standard, defines, roots)
            done = subprocess.run(command, capture_output=True, text=True, timeout=COMPILE_TIMEOUT_S,  # noqa: S603
                                  env=env, cwd=source_folder, check=False)
            if done.returncode != 0:
                raise TargetSizeError(f"{relative} does not compile for {target}:\n{done.stderr.strip()}")
            result.files[relative] = elf_sections(obj.read_bytes())
    return result


def _zig_version(zig: str, env: dict) -> str:
    try:
        done = subprocess.run([zig, "version"], capture_output=True, text=True, timeout=60.0, env=env,  # noqa: S603
                              check=False)
    except OSError as exc:
        raise TargetSizeError(f"{zig} cannot be started: {exc}") from None
    if done.returncode != 0:
        raise TargetSizeError(f"{zig} is not a working zig: {done.stderr.strip()}")
    return done.stdout.strip()
