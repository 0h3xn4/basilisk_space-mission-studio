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
"""The bundled compiler spike (slice FIL-03; design section 10): measure a
zig tree as the installers would ship it.

    python scripts/fil_compiler_spike.py ZIG_FOLDER [--work DIR]

``ZIG_FOLDER`` is an unpacked zig release, for example the ``ziglang``
folder of the PyPI wheel (``packaging/constraints-hashes.txt`` pins it).
The script copies it and cuts the copy to the host: on Linux the C
library of static musl programs only (no glibc, so no LGPL file; owner
answer Q3), on Windows MinGW-w64 only. It prints the sizes (as files and
as ``xz -6``) and, for the full and the cut tree, the time of the
compiler probe and of a 2000-line C file: the first compile (an empty
cache: zig builds its C runtime) and a later one. Each kept part of
``lib/libc`` is listed with its licence.
"""

from __future__ import annotations

import argparse
import lzma
import os
import shutil
import subprocess  # noqa: S404 -- runs the zig given on the command line, as a list
import sys
import tarfile
import tempfile
import time
from pathlib import Path

#: What the cut tree keeps of lib/libc, per host, and the licence of each part.
KEEP = {
    "linux": {"musl": "MIT", "include/any-linux-any": "Linux kernel user headers (GPL-2.0 WITH Linux-syscall-note)",
              "include/generic-musl": "MIT", "include/x86_64-linux-musl": "MIT", "include/x86-linux-any": "Linux "
              "kernel user headers (GPL-2.0 WITH Linux-syscall-note)", "include/aarch64-linux-musl": "MIT",
              "include/aarch64-linux-any": "Linux kernel user headers (GPL-2.0 WITH Linux-syscall-note)"},
    "windows": {"mingw": "MinGW-w64 runtime (ZPL-2.1 and public domain)", "include/any-windows-any":
                "MinGW-w64 headers (ZPL-2.1 and public domain)"},
}
LINES = 2000  # [-] the C file's length


def cut(tree: Path, host: str) -> list[tuple[str, str]]:
    """Removes from ``tree``'s ``lib/libc`` what the host does not need;
    returns the parts kept, each with its licence."""
    libc = tree / "lib" / "libc"
    keep = KEEP[host]
    for path in sorted(libc.iterdir()):
        if path.name == "include":
            for sub in sorted(path.iterdir()):
                if f"include/{sub.name}" not in keep:
                    shutil.rmtree(sub)
        elif path.name not in keep and path.is_dir():
            shutil.rmtree(path)
    return [(part, licence) for part, licence in keep.items() if (libc / part).exists()]


def size(tree: Path) -> tuple[int, int]:
    """[byte] The files, and the tree as a ``tar.xz`` at preset 6."""
    files = sum(p.stat().st_size for p in tree.rglob("*") if p.is_file())
    with tempfile.TemporaryFile() as raw:
        with lzma.open(raw, "wb", preset=6) as xz, tarfile.open(fileobj=xz, mode="w") as tar:
            tar.add(tree, arcname=".")
        return files, raw.tell()


def c_file(folder: Path) -> Path:
    """A C file of :data:`LINES` lines: functions with loops and floats."""
    lines = ["#include <math.h>", "#include <stdio.h>", ""]
    k = 0
    while len(lines) < LINES - 8:
        lines += [f"double f{k}(double x)", "{", f"    double y = x * {k + 1}.0;",
                  "    for (int i = 0; i < 4; ++i) { y = sqrt(fabs(y)) + i; }", "    return y;", "}", ""]
        k += 1
    lines += ["int main(void)", "{", "    double s = 0.0;"] + [f"    s += f{i}(s);" for i in range(0, k, 50)]
    lines += ['    printf("%f\\n", s);', "    return 0;", "}"]
    path = folder / "spike.c"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def timed(command: list[str], env: dict) -> float:
    """[s] The command's wall time; it must succeed."""
    started = time.monotonic()
    subprocess.run(command, check=True, env=env, capture_output=True)  # noqa: S603 -- a fixed list
    return time.monotonic() - started


def measure(zig: Path, work: Path, host: str) -> dict[str, float]:
    """[s] The probe's and the C file's first and later compile times."""
    cache = work / "cache"
    shutil.rmtree(cache, ignore_errors=True)
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(cache), ZIG_LOCAL_CACHE_DIR=str(cache / "local"))
    target = ["-target", "x86_64-linux-musl", "-static"] if host == "linux" else []
    probe = work / "probe.c"
    probe.write_text("#include <stdio.h>\nint main(void) { puts(\"ok\"); return 0; }\n", encoding="utf-8")
    source = c_file(work)
    out = {}
    for name, path in (("probe", probe), ("2000 lines", source)):
        program = work / (path.stem + (".exe" if host == "windows" else ""))
        line = [str(zig), "cc", *target, "-O2", str(path), "-o", str(program), "-lm"]
        out[f"{name}, first"] = timed(line, env)
        program.unlink()
        out[f"{name}, later"] = timed(line, env)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("zig_folder", type=Path)
    parser.add_argument("--work", type=Path, default=None)
    args = parser.parse_args(argv)
    host = "windows" if sys.platform == "win32" else "linux"
    work = args.work or Path(tempfile.mkdtemp(prefix="zigspike"))
    tree = work / "cut"
    shutil.rmtree(tree, ignore_errors=True)
    shutil.copytree(args.zig_folder, tree, symlinks=True)
    kept = cut(tree, host)
    zig_name = "zig.exe" if host == "windows" else "zig"
    for label, folder in (("full", args.zig_folder), ("cut", tree)):
        files, packed = size(folder)
        print(f"{label} tree: {files / 1e6:.1f} MB of files, {packed / 1e6:.1f} MB as tar.xz -6")
        (work / label).mkdir(exist_ok=True)
        for name, seconds in measure(folder / zig_name, work / label, host).items():
            print(f"  {name}: {seconds:.2f} s")
    print("kept of lib/libc:")
    for part, licence in kept:
        print(f"  {part}: {licence}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
