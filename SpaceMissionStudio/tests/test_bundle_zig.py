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
"""The C compiler in the installers (firmware in the loop slice FIL-22,
``packaging/bundle_zig.py``): the pinned wheel is checked, unpacked and
cut to the host with its licence texts; the .deb, the setup program and
the release workflows carry it and check it after the install."""

import hashlib
import importlib.util
import os
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]
_PACKAGING = _ROOT / "packaging"
_WORKFLOWS = _ROOT.parent / ".github" / "workflows"


@pytest.fixture(scope="module")
def zig_bundle():
    spec = importlib.util.spec_from_file_location("bundle_zig_fil22", _PACKAGING / "bundle_zig.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _wheel(path: Path) -> Path:
    """A small stand-in for the ziglang wheel: the parts the cut keeps and
    drops, the licence files, and a member that tries to leave the folder."""
    files = {"ziglang/LICENSE": "The MIT License (Expat)\nCopyright (c) Zig contributors\n",
             "ziglang/__init__.py": "", "ziglang/__main__.py": "", "ziglang/zig": "#!/bin/sh\n",
             "ziglang/lib/std/std.zig": "", "ziglang/lib/libcxx/include/vector": "",
             "ziglang/lib/docs/index.html": "", "ziglang/lib/libtsan/a.c": "",
             "ziglang/lib/libc/musl/COPYRIGHT": "musl as a whole is licensed under the standard MIT license\n",
             "ziglang/lib/libc/musl/src/a.c": "", "ziglang/lib/libc/glibc/LICENSES": "LGPL",
             "ziglang/lib/libc/mingw/COPYING": "MinGW-w64 runtime licensing\n",
             "ziglang/lib/libc/wasi/LICENSE-APACHE-LLVM": "Apache License Version 2.0 with LLVM Exceptions\n",
             "ziglang/lib/libc/include/generic-musl/stdio.h": "", "ziglang/lib/libc/include/generic-glibc/stdio.h": "",
             "ziglang/lib/libc/include/x86_64-linux-gnu/a.h": "", "ziglang/lib/libc/include/any-linux-any/a.h": "",
             "ziglang/lib/libc/include/x86-linux-musl/a.h": "", "ziglang/lib/libc/include/any-windows-any/a.h": "",
             "ziglang/../escape.txt": "outside"}
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
    return path


def _pinned(zig_bundle, monkeypatch, wheel: Path, platform: str) -> None:
    digest = hashlib.sha256(wheel.read_bytes()).hexdigest()
    monkeypatch.setitem(zig_bundle.WHEELS, platform, ("https://example.invalid/ziglang.whl", digest))


def test_the_linux_tree_keeps_musl_and_the_kernel_headers_and_no_glibc(zig_bundle, monkeypatch, tmp_path):
    """The Linux cut: musl and the kernel headers stay, glibc, MinGW, WASI,
    the C++ libraries and the documentation go; the Python wrapper goes;
    zig is executable; NOTICES.txt holds zig's MIT text, LLVM's, musl's,
    the syscall note and the GPL it refers to."""
    wheel = _wheel(tmp_path / "z.whl")
    _pinned(zig_bundle, monkeypatch, wheel, "linux")
    dest = tmp_path / "out" / "compiler" / "zig"
    assert zig_bundle.bundle("linux", dest, tmp_path / "cache", wheel) > 0
    libc = dest / "lib" / "libc"
    assert sorted(p.name for p in libc.iterdir()) == ["include", "musl"]
    assert sorted(p.name for p in (libc / "include").iterdir()) == ["any-linux-any", "generic-musl", "x86-linux-musl"]
    for gone in ("libcxx", "docs", "libtsan"):
        assert not (dest / "lib" / gone).exists(), gone
    assert (dest / "lib" / "std").is_dir() and not (dest / "__init__.py").exists()
    assert not (tmp_path / "out" / "compiler" / "escape.txt").exists() and not (tmp_path / "escape.txt").exists()
    if sys.platform != "win32":
        assert os.access(dest / "zig", os.X_OK)
    text = (dest / "NOTICES.txt").read_text(encoding="utf-8")
    for needed in ("zig 0.17.1", "The MIT License (Expat)", "LLVM Exceptions", "musl as a whole",
                   "normal system calls", "GNU GENERAL PUBLIC LICENSE", "include/any-linux-any: Linux kernel"):
        assert needed in text, needed
    assert "LGPL" not in text and "MinGW-w64 runtime licensing" not in text


def test_the_windows_tree_keeps_mingw_alone(zig_bundle, monkeypatch, tmp_path):
    """The Windows cut keeps MinGW-w64 and its headers, with their text."""
    wheel = _wheel(tmp_path / "z.whl")
    _pinned(zig_bundle, monkeypatch, wheel, "windows")
    dest = tmp_path / "zig"
    zig_bundle.bundle("windows", dest, tmp_path / "cache", wheel)
    libc = dest / "lib" / "libc"
    assert sorted(p.name for p in libc.iterdir()) == ["include", "mingw"]
    assert [p.name for p in (libc / "include").iterdir()] == ["any-windows-any"]
    text = (dest / "NOTICES.txt").read_text(encoding="utf-8")
    assert "MinGW-w64 runtime licensing" in text and "GNU GENERAL PUBLIC LICENSE" not in text


def test_a_wheel_that_differs_from_the_pin_or_a_folder_that_exists_is_refused(zig_bundle, tmp_path):
    """The pinned SHA-256 stops a changed wheel; the destination must not exist."""
    wheel = _wheel(tmp_path / "z.whl")
    with pytest.raises(SystemExit, match="SHA-256 .*expected ea6cc5d8"):
        zig_bundle.fetch_wheel("linux", tmp_path / "cache", wheel)
    (tmp_path / "there").mkdir()
    with pytest.raises(SystemExit, match="exists"):
        zig_bundle.unpack(wheel, tmp_path / "there")


def test_the_pins_are_the_wheels_of_zig_0_17_1(zig_bundle):
    """One wheel per installer platform, of the version the app is tested
    with (decision FC3-1), each with a SHA-256."""
    assert zig_bundle.ZIG_VERSION == "0.17.1"
    for platform, (url, digest) in zig_bundle.WHEELS.items():
        assert url.startswith("https://files.pythonhosted.org/") and "/ziglang-0.17.1-" in url, platform
        assert len(digest) == 64 and int(digest, 16) >= 0


def test_the_installers_carry_the_compiler_where_the_app_looks(zig_bundle):
    """The .deb puts it in /opt/spacemissionstudio/compiler/zig with its
    notices, the setup program in {app}\\compiler\\zig (both next to the
    bundled Python, where fil.compilers.bundled_zig looks), and the
    workflows build it and check it after the install."""
    deb = (_PACKAGING / "build_deb.sh").read_text(encoding="utf-8")
    assert 'bundle_zig.py" --platform linux --dest "$staging$install_dir/compiler/zig"' in deb
    assert "usr/share/doc/spacemissionstudio/compiler/NOTICES.txt" in deb
    iss = (_PACKAGING / "windows" / "spacemissionstudio.iss").read_text(encoding="utf-8")
    assert 'Source: "{#ZigDir}\\*"; DestDir: "{app}\\compiler\\zig"' in iss
    for name in ("spacemissionstudio-release.yml", "spacemissionstudio-windows-installer.yml"):
        flow = (_WORKFLOWS / name).read_text(encoding="utf-8")
        assert "bundle_zig.py --platform windows" in flow and '"/DZigDir=$env:ZIG_DIR"' in flow, name
        assert "check_bundled_compiler.py" in flow, name
    release = (_WORKFLOWS / "spacemissionstudio-release.yml").read_text(encoding="utf-8")
    assert '"$python" -I "$RUNNER_TEMP/check_bundled_compiler.py"' in release


def _zig() -> str | None:
    found = os.environ.get("SMS_TEST_ZIG") or shutil.which("zig")
    return found if found and Path(found).is_file() else None


def test_the_installed_check_builds_and_passes_the_reference_firmware(monkeypatch, tmp_path, capsys):
    """check_bundled_compiler.py with zig as the bundled compiler: the
    reference firmware builds and passes RW-01 and RW-02; without a bundled
    compiler it says so with status 1."""
    pytest.importorskip("Basilisk")
    spec = importlib.util.spec_from_file_location("check_bundled_compiler_fil22",
                                                  _PACKAGING / "check_bundled_compiler.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    monkeypatch.setattr("spacemissionstudio.fil.project.data_dir", lambda: tmp_path / "fil")
    monkeypatch.setattr("spacemissionstudio.fil.compilers.bundled_zig", lambda: None)
    assert check.main([str(_ROOT / "tests" / "data" / "fil" / "rw_reference" / "rw_firmware.c")]) == 1
    assert "no bundled compiler" in capsys.readouterr().err
    zig = _zig()
    if zig is None:
        pytest.skip("no zig: set SMS_TEST_ZIG or put zig on the PATH")
    monkeypatch.setattr("spacemissionstudio.fil.compilers.bundled_zig", lambda: zig)
    assert check.main([str(_ROOT / "tests" / "data" / "fil" / "rw_reference" / "rw_firmware.c")]) == 0
    out = capsys.readouterr().out
    assert "build status 0" in out and "Cases:     2 passed" in out
