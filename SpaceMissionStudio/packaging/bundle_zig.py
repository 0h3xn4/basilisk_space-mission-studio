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
"""Build the C compiler that the .deb and the Windows setup program ship.

Firmware in the loop slice FIL-22 (``docs/developer/firmware-in-the-loop-design.md``
sections 10.3 and 10.5, decisions FC3-1 and FC3-2). Downloads the pinned
``ziglang`` wheel from PyPI, checks its SHA-256, and unpacks its zig tree
into ``--dest``, cut to the host:

- out go the C++ libraries, the thread sanitiser, the unwinder, lldb and
  the documentation, and the C libraries and headers of other systems;
- on Linux the tree keeps musl and the kernel's user headers, so the app
  builds static musl programs and no LGPL file ships (owner answer Q3);
- on Windows it keeps MinGW-w64.

``--dest`` also gets ``NOTICES.txt``: the licence of zig and of each part
kept, with the texts the licences ask for. The app finds the compiler at
``<install>/compiler/zig`` (``fil.compilers.bundled_zig``)::

    python packaging/bundle_zig.py --platform linux --dest /tmp/stage/opt/spacemissionstudio/compiler/zig
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import stat
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ZIG_VERSION = "0.17.1"
# The wheels of https://pypi.org/project/ziglang/0.17.1/ (the zig project's builds, repackaged): URL, SHA-256.
WHEELS = {
    "linux": ("https://files.pythonhosted.org/packages/59/e3/2a34676370a11c36b7cd04ffb2439c1089c0530cf4b01408c77cf7"
              "f8d9c3/ziglang-0.17.1-py3-none-manylinux_2_12_x86_64.manylinux2010_x86_64.musllinux_1_1_x86_64.whl",
              "ea6cc5d87b033cf0aedfbc8f9549a908cae6c50ac31f1698188fa48a74524b54"),
    "windows": ("https://files.pythonhosted.org/packages/c8/6c/2013114fa780f0cf490cdc98bdd5bf7dce706a5dbd86e50ec41"
                "32cf7d4b1/ziglang-0.17.1-py3-none-win_amd64.whl",
                "69c3dfc3aff6a297ec4017aa904782c0e450eb988982d7f675d83edce27526fb"),
}
# Parts of lib/ that no C build of the app needs (design section 10.3).
DROPPED = ("libcxx", "libcxxabi", "libtsan", "libunwind", "lldb", "docs")
_KERNEL = "Linux kernel user headers (GPL-2.0-only WITH Linux-syscall-note)"
_MINGW = "MinGW-w64 runtime and headers (ZPL-2.1 and public domain)"
# What stays of lib/libc on each host, with its licence. Linux: musl and the kernel's headers for 64-bit and
# 32-bit x86 (the 32-bit build of slice FIL-40) and for Arm; generic-musl also serves the microcontroller
# targets of `fil size` (slice FIL-41).
KEEP = {
    "linux": {"musl": "musl (MIT)", "include/generic-musl": "musl (MIT)", "include/x86_64-linux-musl": "musl (MIT)",
              "include/x86-linux-musl": "musl (MIT)", "include/aarch64-linux-musl": "musl (MIT)",
              "include/arm-linux-musl": "musl (MIT)", "include/any-linux-any": _KERNEL,
              "include/x86-linux-any": _KERNEL, "include/aarch64-linux-any": _KERNEL, "include/arm-linux-any": _KERNEL},
    "windows": {"mingw": _MINGW, "include/any-windows-any": _MINGW},
}
# Licence texts in the tree, read before the cut: (path in lib/, the heading in NOTICES.txt). The zig
# executable holds LLVM, Clang and LLD (Apache-2.0 WITH LLVM-exception); lib/include holds Clang's headers.
TEXTS = {
    "linux": (("libc/musl/COPYRIGHT", "musl"),),
    "windows": (("libc/mingw/COPYING", "MinGW-w64"),),
}
LLVM_TEXT = "libc/wasi/LICENSE-APACHE-LLVM"
# The GPL version 2 that the kernel headers' note refers to: Debian's /usr/share/common-licenses/GPL-2 (the FSF's
# text), SHA-256 8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643.
GPL_TEXT = Path(__file__).resolve().parent / "legal" / "texts" / "zig" / "GPL-2.0-only.txt"
SYSCALL_NOTE = """NOTE! This copyright does *not* cover user programs that use kernel
services by normal system calls - this is merely considered normal use
of the kernel, and does *not* fall under the heading of "derived work".
Also note that the GPL below is copyrighted by the Free Software
Foundation, but the instance of code that it refers to (the Linux
kernel) is copyrighted by me and others who actually wrote it.

The headers under lib/libc/include/*-linux-any are the Linux kernel's
user-space API headers, used by programs under this note
(SPDX: GPL-2.0-only WITH Linux-syscall-note)."""


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch_wheel(platform: str, cache: Path, wheel: Path | None = None, download=urllib.request.urlopen) -> Path:
    """The platform's zig wheel, checked against its pinned SHA-256
    (SystemExit when it differs): ``wheel`` when given, else the cached
    or downloaded file."""
    url, expected = WHEELS[platform]
    if wheel is None:
        cache.mkdir(parents=True, exist_ok=True)
        wheel = cache / url.rsplit("/", 1)[1]
        if not wheel.is_file() or sha256_of(wheel) != expected:
            print(f"Downloading {url} ...", flush=True)
            partial = wheel.with_suffix(".part")
            with download(url, timeout=600) as response, partial.open("wb") as out:
                shutil.copyfileobj(response, out)
            partial.replace(wheel)
    actual = sha256_of(wheel)
    if actual != expected:
        raise SystemExit(f"{wheel}: SHA-256 {actual}, expected {expected}")
    return wheel


def unpack(wheel: Path, dest: Path) -> None:
    """The wheel's ``ziglang/`` folder as ``dest``, without the Python
    wrapper; the zig executable is made executable (a zip keeps no mode)."""
    if dest.exists():
        raise SystemExit(f"{dest} exists; remove it first")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch, zipfile.ZipFile(wheel) as archive:
        for member in archive.namelist():
            if not member.startswith("ziglang/") or ".." in Path(member).parts:
                continue
            archive.extract(member, scratch)
        shutil.move(str(Path(scratch) / "ziglang"), str(dest))
    for name in ("__init__.py", "__main__.py", "__pycache__"):
        path = dest / name
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()
    for name in ("zig", "zig.exe"):
        if (dest / name).is_file():
            (dest / name).chmod((dest / name).stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def read_texts(tree: Path, platform: str) -> list[tuple[str, str]]:
    """(heading, text) of each licence text the kept parts need, read from
    the tree before the cut takes their folders away."""
    lib = tree / "lib"
    texts = [("zig (MIT)", (tree / "LICENSE").read_text(encoding="utf-8"))]
    if (lib / LLVM_TEXT).is_file():
        texts.append(("LLVM, Clang and LLD in the zig executable, and Clang's headers in lib/include "
                      "(Apache-2.0 WITH LLVM-exception)", (lib / LLVM_TEXT).read_text(encoding="utf-8")))
    for relative, heading in TEXTS[platform]:
        if (lib / relative).is_file():
            texts.append((heading, (lib / relative).read_text(encoding="utf-8")))
    if platform == "linux":
        texts.append((_KERNEL, SYSCALL_NOTE + "\n\n" + GPL_TEXT.read_text(encoding="utf-8")))
    return texts


def cut(tree: Path, platform: str) -> list[tuple[str, str]]:
    """Removes from ``tree`` what the host does not need (module text);
    returns the parts of ``lib/libc`` kept, each with its licence."""
    lib = tree / "lib"
    for name in DROPPED:
        if (lib / name).is_dir():
            shutil.rmtree(lib / name)
    libc = lib / "libc"
    keep = KEEP[platform]
    for path in sorted(libc.iterdir()):
        if path.name == "include":
            for sub in sorted(path.iterdir()):
                if f"include/{sub.name}" not in keep:
                    shutil.rmtree(sub)
        elif path.is_dir() and path.name not in keep:
            shutil.rmtree(path)
        elif path.is_file() and platform == "windows":
            path.unlink()  # musl's and glibc's loose files at the top (libc.S and the like)
    return [(part, licence) for part, licence in keep.items() if (libc / part).exists()]


def notices(platform: str, texts: list[tuple[str, str]], kept: list[tuple[str, str]]) -> str:
    """``NOTICES.txt``: what the folder is, the parts kept with their
    licences, then each licence text."""
    lines = [f"The C compiler of SpaceMissionStudio: zig {ZIG_VERSION}, from the ziglang wheel on PyPI,",
             f"cut to the {platform} host by packaging/bundle_zig.py (firmware in the loop, slice FIL-22).",
             "", "Parts of lib/libc kept, with their licences:"]
    lines += [f"  {part}: {licence}" for part, licence in kept]
    for heading, text in texts:
        lines += ["", "=" * 78, heading, "=" * 78, "", text.rstrip()]
    return "\n".join(lines) + "\n"


def tree_size(tree: Path) -> int:
    """[byte] The files of ``tree``."""
    return sum(p.stat().st_size for p in tree.rglob("*") if p.is_file())


def bundle(platform: str, dest: Path, cache: Path, wheel: Path | None = None) -> int:
    """Fetch, unpack and cut the compiler into ``dest`` with its notices; [byte] its size."""
    unpack(fetch_wheel(platform, cache, wheel), dest)
    texts = read_texts(dest, platform)
    kept = cut(dest, platform)
    (dest / "NOTICES.txt").write_text(notices(platform, texts, kept), encoding="utf-8")
    return tree_size(dest)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--platform", choices=sorted(WHEELS), required=True)
    parser.add_argument("--dest", type=Path, required=True, help="folder to create (must not exist)")
    parser.add_argument("--cache", type=Path, default=Path(__file__).resolve().parent / ".zig-cache",
                        help="where the downloaded wheel is kept between builds")
    parser.add_argument("--wheel", type=Path, help="a ziglang wheel already on disk (still checked)")
    args = parser.parse_args(argv)
    size = bundle(args.platform, args.dest, args.cache, args.wheel)
    print(f"zig {ZIG_VERSION} for {args.platform} in {args.dest}: {size / 1e6:.1f} MB of files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
