#  SpaceMissionStudio
#
#  Licensor: 0h3xn4 (https://github.com/0h3xn4)
#
#  Licensed under the EUPL
#
#  SPDX-License-Identifier: EUPL-1.2
#
"""Collect the Windows stack: Python, Qt, NumPy and Basilisk built with GCC,
without Microsoft's redistributable runtime files (decision WIN-3).

The owner's rule (2026-12-26): nothing proprietary in the app. The wheels
that PyPI has for Windows are built with Microsoft's compiler and need its
runtime libraries, so the Windows installer takes this stack instead:

* Python, Qt and Qt for Python from MSYS2's UCRT64 packages (GCC);
* Basilisk, MuJoCo, NumPy, pandas and the other packages with compiled code
  from their source releases, at the versions of ``constraints.txt``, by
  the scripts in ``packaging/windows/gcc`` with the same GCC.

Run it with MSYS2's Python on Windows, after pacman installed the packages::

    python packaging/windows_stack.py --prefix C:/msys64/ucrt64 --basilisk C:/b/out \
        --wheels C:/wheels --own C:/own --dest C:/stack

It copies what the app uses, follows the DLL imports of every binary to
their end, and stops when a DLL is missing or is one of Microsoft's
redistributable files (:data:`MICROSOFT_RUNTIME`). ``STACK.json`` names
each MSYS2 package with its version, licence and files; their
licence texts go to ``licenses/msys2/``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import zipfile
from importlib import metadata
from pathlib import Path

#: Microsoft's redistributable runtime files (Visual C++, OpenMP, AMP). The parts of Windows itself
#: (``ucrtbase.dll``, ``api-ms-win-*``) are not among them: every Windows 10 and 11 has those.
MICROSOFT_RUNTIME = re.compile(
    r"^(vcruntime\d+|msvcp\d+|msvcr\d+|concrt\d+|vcomp\d+|vcamp\d+|vccorlib\d+|mfc\d+)[^/\\]*\.dll$", re.IGNORECASE)
#: A wheel can carry one under a name with a hash (``msvcp140-<hash>.dll``): the pattern covers those too.

STACK_FILE = "STACK.json"
PACKAGE_PREFIX = "mingw-w64-ucrt-x86_64-"
#: Texts for the packages that carry none.
LICENCE_TEXTS = Path(__file__).resolve().parent / "legal" / "texts" / "msys2"

#: The Python packages the stack takes from MSYS2, whose version is not the one in ``constraints.txt``.
NOT_PINNED = ("PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6")
#: Libraries under the GPL alone. No other part may load one: MSYS2's Pillow does (libimagequant, and JBIG-KIT
#: through libtiff), so Pillow and libtiff are compiled without them.
GPL_ONLY_PACKAGES = ("libimagequant", "jbigkit", "readline", "x264", "x265", "ffmpeg")
#: The Qt modules of PySide6 that the app and its tests import, and those they need.
QT_MODULES = ("QtCore", "QtGui", "QtWidgets", "QtNetwork", "QtSvg", "QtSvgWidgets", "QtPrintSupport", "QtOpenGL",
              "QtOpenGLWidgets", "QtQml", "QtQuick", "QtQuickWidgets", "QtWebChannel", "QtPositioning",
              "QtWebEngineCore", "QtWebEngineWidgets", "QtPdf", "QtTest")
QT_PLUGINS = ("platforms", "imageformats", "iconengines", "styles", "tls", "networkinformation")
#: Parts of the standard library that the app does not use (as bundle_python.PRUNE_PYTHON).
STDLIB_LEFT_OUT = re.compile(r"^(site-packages|test|tkinter|idlelib|turtledemo|config-[^/]*|ensurepip)(/|$)"
                             r"|^turtle\.py$|^EXTERNALLY-MANAGED$|^lib-dynload/(_tkinter|_dbm|_gdbm|_test|_ctypes_test|_xxtest|xx)"
                             r"|(^|/)__pycache__(/|$)")
BINARY = {".dll", ".exe", ".pyd"}


#: ``bin/qt.conf``: where Qt finds its files, for python.exe and QtWebEngineProcess.exe. Without it Qt takes
#: ``bin`` itself for its prefix once MSYS2 is not there, and finds no platform plugin.
QT_CONF = """[Paths]
Prefix=..
Binaries=bin
Libraries=lib
LibraryExecutables=bin
Plugins=share/qt6/plugins
ArchData=share/qt6
Data=share/qt6
Translations=share/qt6/translations
"""


class StackError(RuntimeError):
    """The stack cannot be collected; the message says why."""


def imports(path: Path) -> list[str]:
    """The DLLs a 64-bit Windows binary imports, delay-loaded ones included, in lower case. Empty for a
    file that is not one."""
    data = path.read_bytes()
    if data[:2] != b"MZ":
        return []
    header = struct.unpack_from("<I", data, 0x3C)[0]
    if data[header:header + 4] != b"PE\0\0":
        return []
    sections, optional = struct.unpack_from("<H", data, header + 6)[0], struct.unpack_from("<H", data, header + 20)[0]
    start = header + 24
    if struct.unpack_from("<H", data, start)[0] != 0x20B:  # PE32+
        return []
    table = [struct.unpack_from("<IIII", data, start + optional + 40 * k + 8) for k in range(sections)]

    def offset(address: int) -> int:
        """The place in the file of a relative virtual address."""
        for _size, virtual, raw_size, raw in table:
            if virtual <= address < virtual + raw_size:
                return raw + address - virtual
        raise StackError(f"{path.name}: the import table points outside the file")

    names = []
    # data directories 1 (imports: 20-byte entries, the name at 12) and 13 (delayed: 32 bytes, the name at 4)
    for directory, size, name_at in ((1, 20, 12), (13, 32, 4)):
        address = struct.unpack_from("<I", data, start + 112 + 8 * directory)[0]
        if not address:
            continue
        entry = offset(address)
        while name := struct.unpack_from("<I", data, entry + name_at)[0]:
            text = offset(name)
            names.append(data[text:data.index(b"\0", text)].decode("ascii").lower())
            entry += size
    return names


def microsoft_files(root: Path) -> list[str]:
    """Every file of Microsoft's redistributable runtime under ``root``, and every binary that
    imports one. Empty for a bundle that keeps the owner's rule."""
    found = []
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in BINARY or not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if MICROSOFT_RUNTIME.match(path.name):
            found.append(relative)
            continue
        needed = sorted({name for name in imports(path) if MICROSOFT_RUNTIME.match(name)})
        if needed:
            found.append(f"{relative} (needs {', '.join(needed)})")
    return found


def needed_by(root: Path, files: list[str]) -> list[str]:
    """The binaries under ``root`` that import one of ``files``."""
    names = {Path(name).name.lower() for name in files}
    return sorted(path.name for path in root.rglob("*") if path.suffix.lower() in BINARY and names & set(imports(path)))


def is_part_of_windows(name: str, system: Path) -> bool:
    return name.startswith(("api-ms-win-", "ext-ms-")) or (system / name).is_file()


def copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


def copy_tree(source: Path, target: Path, left_out: re.Pattern | None = None) -> None:
    for path in source.rglob("*"):
        relative = path.relative_to(source).as_posix()
        if path.is_file() and not (left_out and left_out.search(relative)):
            copy(path, target / relative)


def add_imported_libraries(dest: Path, search: list[Path], system: Path) -> list[str]:
    """Copy into ``dest/bin`` every DLL that a binary under ``dest`` imports, and theirs in turn.
    Raises :class:`StackError` for one that is neither found nor a part of Windows."""
    present = {path.name.lower() for path in dest.rglob("*") if path.suffix.lower() in BINARY}
    waiting = [path for path in dest.rglob("*") if path.suffix.lower() in BINARY]
    added, missing = [], []
    while waiting:
        path = waiting.pop()
        for name in imports(path):
            if name in present:
                continue
            present.add(name)
            source = next((folder / name for folder in search if (folder / name).is_file()), None)
            if source is not None and not MICROSOFT_RUNTIME.match(name):
                target = dest / "bin" / source.resolve().name
                copy(source, target)
                added.append(target.name)
                waiting.append(target)
            elif not is_part_of_windows(name, system):
                missing.append(f"{path.name} needs {name}")
    if missing:
        raise StackError("DLLs that are not found: " + "; ".join(sorted(missing)))
    return sorted(added)


def pacman(*arguments: str) -> str:
    return subprocess.run([shutil.which("pacman") or "C:/msys64/usr/bin/pacman.exe", *arguments],  # noqa: S603
                          check=True, capture_output=True, text=True, encoding="utf-8",
                          env=dict(os.environ, LC_ALL="C")).stdout


def owners() -> dict[str, str]:
    """The MSYS2 package of every installed file, by its path below the UCRT64 prefix in lower case."""
    found = {}
    for line in pacman("-Ql").splitlines():
        package, _, path = line.partition(" ")
        if path.startswith("/ucrt64/") and not path.endswith("/"):
            found[path.removeprefix("/ucrt64/").lower()] = package
    return found


def package_records(names: list[str]) -> list[dict]:
    """Version, licence and web page of each package, from pacman."""
    records = []
    for block in pacman("-Qi", *names).strip().split("\n\n"):
        fields = dict((key.strip(), value.strip()) for key, _, value in
                      (line.partition(" : ") for line in block.splitlines()) if value)
        records.append({"name": fields["Name"], "version": fields["Version"], "licence": fields.get("Licenses", ""),
                        "url": fields.get("URL", "")})
    return records


def database_folder(name: str, version: str) -> str:
    """The folder of a package in pacman's database. Windows allows no ":" in a name: MSYS2 writes the
    character U+F03A in its place."""
    folder = f"{name}-{version}"
    return folder.replace(":", "\uf03a") if os.name == "nt" else folder


def source_archive(database: Path, name: str, version: str) -> str:
    """The file name of MSYS2's source package that ``name`` was built from: the upstream source, the patches
    and the build script. pacman's ``desc`` file names the base package, for example ``gcc`` for ``libgomp``."""
    lines = (database / database_folder(name, version) / "desc").read_text(encoding="utf-8").splitlines()
    base = lines[lines.index("%BASE%") + 1] if "%BASE%" in lines else name
    return f"{base}-{version.replace(':', '~')}.src.tar.zst"


def python_packages(site: Path) -> list[str]:
    """``name==version`` of every Python package in ``site``, from its metadata."""
    return sorted((f"{found.metadata['Name']}=={found.version}" for found in metadata.distributions(path=[str(site)])),
                  key=str.lower)


def write_metadata(site: Path, name: str, record: dict) -> list[Path]:
    """Name and version of Qt for Python, which MSYS2 packages without them: pip takes the requirement as met,
    and the app and the bill of materials name the version. ``record`` is the package's pacman record.
    Returns the files written."""
    version = record["version"].rpartition("-")[0]
    folder = site / f"{name}-{version}.dist-info"
    folder.mkdir(parents=True)
    (folder / "METADATA").write_text(
        f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\nSummary: Qt for Python, compiled by MSYS2\n"
        f"Home-page: {record['url']}\nLicense: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only\n", encoding="utf-8", newline="\n")
    (folder / "INSTALLER").write_text("MSYS2\n", encoding="utf-8", newline="\n")
    return sorted(folder.iterdir())


def unpack_wheel(wheel: Path, site: Path) -> None:
    """Unpack a wheel that this GCC built, or a pure Python one, into ``site``."""
    if not wheel.name.endswith(("-any.whl", "-mingw_x86_64_ucrt_gnu.whl")):
        raise StackError(f"{wheel.name} is not built with this GCC")
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(site, [name for name in archive.namelist() if ".data/" not in name])  # noqa: S202 (our build)


def collect(prefix: Path, basilisk: Path, wheels: Path, own: Path, dest: Path) -> dict:
    """Build the stack in ``dest`` and return what ``STACK.json`` holds."""
    if dest.exists():
        raise StackError(f"{dest} exists; remove it first")
    owner = owners()
    library = next(prefix.glob("lib/python3.*/os.py")).parent
    site, target_site = library / "site-packages", dest / "lib" / library.name / "site-packages"
    for name in ("python.exe", "pythonw.exe"):
        copy(prefix / "bin" / name, dest / "bin" / name)
    copy(prefix / "bin" / "libpython3.dll", dest / "bin" / "libpython3.dll")
    copy_tree(library, dest / "lib" / library.name, STDLIB_LEFT_OUT)
    for wheel in sorted(wheels.glob("*.whl")):
        unpack_wheel(wheel, target_site)
    copy_tree(site / "shiboken6", target_site / "shiboken6")
    for source in (site / "PySide6").iterdir():
        module = source.name.split(".")[0]
        if source.is_file() and (not module.startswith("Qt") or module in QT_MODULES):
            copy(source, target_site / "PySide6" / source.name)
    for name in ("PySide6", "shiboken6"):
        record, = package_records([PACKAGE_PREFIX + name.lower()])
        for path in write_metadata(target_site, name, record):
            owner[path.relative_to(dest).as_posix().lower()] = record["name"]
    qt = prefix / "share" / "qt6"
    for name in QT_PLUGINS:
        copy_tree(qt / "plugins" / name, dest / "share" / "qt6" / "plugins" / name)
    copy_tree(qt / "resources", dest / "share" / "qt6" / "resources")
    copy_tree(qt / "translations" / "qtwebengine_locales",
              dest / "share" / "qt6" / "translations" / "qtwebengine_locales")
    copy(qt / "bin" / "QtWebEngineProcess.exe", dest / "bin" / "QtWebEngineProcess.exe")  # beside its DLLs
    (dest / "bin" / "qt.conf").write_text(QT_CONF, encoding="utf-8", newline="\n")
    copy_tree(basilisk, target_site)
    system = Path(os.environ.get("SYSTEMROOT", "C:/Windows")) / "System32"
    add_imported_libraries(dest, [own, prefix / "bin"], system)
    microsoft = microsoft_files(dest)
    if microsoft:
        raise StackError("Microsoft runtime files in the stack: " + "; ".join(microsoft))
    compiled = {path.name for path in own.glob("*.dll")}
    for text in own.glob("LICENSE.*.txt"):
        copy(text, dest / "licenses" / text.name)
    files: dict[str, list[str]] = {}
    for path in sorted(p for p in dest.rglob("*") if p.is_file()):
        relative = path.relative_to(dest).as_posix()
        source = "share/qt6/bin/qtwebengineprocess.exe" if path.name == "QtWebEngineProcess.exe" else relative.lower()
        # A Python package of MSYS2 that only built the others (NumPy 2.5) has files at the paths of ours.
        if source in owner and path.name not in compiled and not owner[source].startswith(PACKAGE_PREFIX + "python-"):
            files.setdefault(owner[source], []).append(relative)
    gpl = sorted(set(files) & {PACKAGE_PREFIX + name for name in GPL_ONLY_PACKAGES})
    if gpl:
        raise StackError("libraries under the GPL alone in the stack: " + ", ".join(
            f"{name} ({', '.join(files[name])}, needed by {', '.join(needed_by(dest, files[name]))})" for name in gpl))
    records = package_records(sorted(files))
    for record in records:
        texts = [path for path, package in owner.items()
                 if package == record["name"] and path.startswith("share/licenses/")]
        for path in texts:
            copy(prefix / path, dest / "licenses" / "msys2" / Path(path).relative_to("share/licenses"))
        kept = [f"licenses/msys2/{Path(path).relative_to('share/licenses').as_posix()}" for path in texts]
        short = record["name"].removeprefix(PACKAGE_PREFIX)
        if not texts and (LICENCE_TEXTS / f"LICENSE.{short}.txt").is_file():
            kept = [f"licenses/msys2/{short}/LICENSE.txt"]
            copy(LICENCE_TEXTS / f"LICENSE.{short}.txt", dest / kept[0])
        record["licence_files"] = sorted(kept)
        record["files"] = files[record["name"]]
        record["source"] = source_archive(prefix.parent / "var/lib/pacman/local", record["name"], record["version"])
    stack = {"packages": records, "python": python_packages(target_site)}
    (dest / STACK_FILE).write_text(json.dumps(stack, indent=1) + "\n", encoding="utf-8")
    return stack


def pack(folder: Path, archive: Path) -> str:
    """Write ``folder`` as ``python/`` into a ``.tar.gz``, files in order and without owners; return its SHA-256.
    gzip, not a stronger format: the ``tar`` of every Windows 10 and 11 reads it (``install.ps1``)."""

    def plain(entry: tarfile.TarInfo) -> tarfile.TarInfo:
        entry.uid = entry.gid = 0
        entry.uname = entry.gname = ""
        entry.mode = 0o755 if entry.isdir() or entry.name.endswith(tuple(BINARY)) else 0o644
        return entry

    with tarfile.open(archive, "w:gz") as tar:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                tar.add(path, f"python/{path.relative_to(folder).as_posix()}", recursive=False, filter=plain)
    digest = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--prefix", type=Path, required=True, help="MSYS2's ucrt64 folder")
    parser.add_argument("--basilisk", type=Path, required=True, help="the folder of the GCC build of Basilisk")
    parser.add_argument("--wheels", type=Path, required=True, help="folder of the wheels this GCC built, and pip's")
    parser.add_argument("--own", type=Path, required=True,
                        help="folder of the libraries compiled here, used in place of MSYS2's (libtiff without JBIG-KIT)")
    parser.add_argument("--dest", type=Path, required=True, help="folder to create")
    parser.add_argument("--archive", type=Path, help="also pack DEST into this .tar.gz")
    args = parser.parse_args(argv)
    try:
        stack = collect(args.prefix, args.basilisk, args.wheels, args.own, args.dest)
    except StackError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for record in stack["packages"]:
        print(f"{record['name'].removeprefix(PACKAGE_PREFIX)} {record['version']} | {record['licence']} | "
              f"{len(record['files'])} files, {len(record['licence_files'])} licence texts")
    if args.archive:
        digest = pack(args.dest, args.archive)
        print(f"{args.archive.name}: {args.archive.stat().st_size} bytes, SHA-256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
