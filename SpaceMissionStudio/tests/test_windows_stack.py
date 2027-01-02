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

"""The Windows stack: Python, Qt, NumPy and Basilisk built with GCC, without one of Microsoft's
redistributable runtime files (owner, 2026-12-26: "nothing proprietary"; decision WIN-3)."""

import re
import struct
import sys
import zipfile
from pathlib import Path

import pytest

_PACKAGING = Path(__file__).resolve().parents[1] / "packaging"


@pytest.fixture
def stack(monkeypatch):
    """``packaging/windows_stack.py`` of this checkout."""
    monkeypatch.syspath_prepend(str(_PACKAGING))
    import windows_stack
    return windows_stack


@pytest.fixture
def bundle(monkeypatch):
    """``packaging/bundle_python.py`` of this checkout."""
    monkeypatch.syspath_prepend(str(_PACKAGING))
    import bundle_python
    return bundle_python


def _binary(path: Path, imported=(), delayed=()) -> Path:
    """Write the smallest 64-bit Windows binary with these imports: one section at address 0x1000."""
    base = 0x1000
    body = bytearray(20 * (len(imported) + 1) + 32 * (len(delayed) + 1))
    delayed_at = 20 * (len(imported) + 1)
    for places, size, name_at, names in ((0, 20, 12, imported), (delayed_at, 32, 4, delayed)):
        for k, name in enumerate(names):
            struct.pack_into("<I", body, places + k * size + name_at, base + len(body))
            body += name.encode("ascii") + b"\0"
    optional = bytearray(112 + 16 * 8)
    struct.pack_into("<H", optional, 0, 0x20B)
    if imported:
        struct.pack_into("<I", optional, 112 + 8, base)
    if delayed:
        struct.pack_into("<I", optional, 112 + 13 * 8, base + delayed_at)
    head = b"MZ" + bytes(0x3A) + struct.pack("<I", 0x40)
    coff = b"PE\0\0" + struct.pack("<HHIIIHH", 0x8664, 1, 0, 0, 0, len(optional), 0)
    raw = len(head) + len(coff) + len(optional) + 40
    section = b".idata\0\0" + struct.pack("<IIII", len(body), base, len(body), raw) + bytes(16)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(head + coff + bytes(optional) + section + bytes(body))
    return path


def test_the_imports_of_a_binary_are_read(stack, tmp_path):
    """Normal and delay-loaded imports both count; a file that is no Windows binary has none."""
    binary = _binary(tmp_path / "a.dll", ["KERNEL32.dll", "libstdc++-6.dll"], ["VCRUNTIME140.dll"])
    assert stack.imports(binary) == ["kernel32.dll", "libstdc++-6.dll", "vcruntime140.dll"]
    assert stack.imports(_binary(tmp_path / "b.dll")) == []
    (tmp_path / "c.dll").write_text("text", encoding="utf-8")
    assert stack.imports(tmp_path / "c.dll") == []


@pytest.mark.parametrize("name", ["vcruntime140.dll", "vcruntime140_1.dll", "MSVCP140.dll", "msvcp140_2.dll",
                                  "msvcp140-1a2b3c.dll", "concrt140.dll", "vcomp140.dll", "vccorlib140.dll"])
def test_a_microsoft_file_and_a_binary_that_needs_one_are_found(stack, tmp_path, name):
    """The check finds the file itself, and a binary that imports one that is not there."""
    _binary(tmp_path / "bin" / name)
    _binary(tmp_path / "site" / "module.pyd", ["kernel32.dll", name])
    _binary(tmp_path / "site" / "clean.pyd", ["kernel32.dll", "ucrtbase.dll", "api-ms-win-crt-heap-l1-1-0.dll"])
    assert stack.microsoft_files(tmp_path) == [f"bin/{name}", f"site/module.pyd (needs {name.lower()})"]


def test_the_libraries_are_followed_to_their_end(stack, tmp_path):
    """A module's DLLs, and theirs, come along; one of Windows itself does not; a missing one stops the build."""
    _binary(tmp_path / "dest" / "module.pyd", ["one.dll", "kernel32.dll"])
    _binary(tmp_path / "msys" / "one.dll", ["two.dll", "api-ms-win-crt-heap-l1-1-0.dll"])
    _binary(tmp_path / "msys" / "two.dll", ["one.dll"])
    _binary(tmp_path / "system" / "kernel32.dll")
    assert stack.add_imported_libraries(tmp_path / "dest", [tmp_path / "msys"], tmp_path / "system") == ["one.dll", "two.dll"]
    assert (tmp_path / "dest" / "bin" / "two.dll").is_file()
    _binary(tmp_path / "dest" / "other.pyd", ["three.dll"])
    with pytest.raises(stack.StackError, match="other.pyd needs three.dll"):
        stack.add_imported_libraries(tmp_path / "dest", [tmp_path / "msys"], tmp_path / "system")


def test_a_microsoft_file_beside_the_compiler_is_not_taken(stack, tmp_path):
    """A module that needs vcruntime140.dll is an error even when a copy lies in the search path."""
    _binary(tmp_path / "dest" / "module.pyd", ["vcruntime140.dll"])
    _binary(tmp_path / "msys" / "vcruntime140.dll")
    (tmp_path / "system").mkdir()
    with pytest.raises(stack.StackError, match="module.pyd needs vcruntime140.dll"):
        stack.add_imported_libraries(tmp_path / "dest", [tmp_path / "msys"], tmp_path / "system")


def test_only_wheels_of_this_compiler_or_pure_python_are_unpacked(stack, tmp_path):
    """PyPI's Windows wheels are Visual C++ builds: the stack refuses one."""
    for name in ("a-1-cp314-cp314-mingw_x86_64_ucrt_gnu.whl", "b-1-py3-none-any.whl", "c-1-cp314-cp314-win_amd64.whl"):
        with zipfile.ZipFile(tmp_path / name, "w") as archive:
            archive.writestr(f"{name[0]}/__init__.py", "")
            archive.writestr(f"{name[0]}-1.data/scripts/tool.py", "")
    site = tmp_path / "site"
    stack.unpack_wheel(tmp_path / "a-1-cp314-cp314-mingw_x86_64_ucrt_gnu.whl", site)
    stack.unpack_wheel(tmp_path / "b-1-py3-none-any.whl", site)
    assert sorted(path.name for path in site.iterdir()) == ["a", "b"]
    with pytest.raises(stack.StackError, match="not built with this GCC"):
        stack.unpack_wheel(tmp_path / "c-1-cp314-cp314-win_amd64.whl", site)


def test_the_pins_on_the_stack_leave_out_what_msys2_provides(stack, bundle, tmp_path):
    """Qt for Python comes from MSYS2 at its own version; every other package keeps its pin and digests."""
    constraints = _PACKAGING / "constraints-hashes.txt"
    kept = bundle.read_pins(bundle.stack_pins(constraints, tmp_path))
    everything = bundle.read_pins(constraints)
    taken = {bundle.normalise(name) for name in stack.NOT_PINNED}
    assert set(everything) - set(kept) == taken
    assert all(kept[name] == everything[name] for name in kept)


def test_the_commands_of_pip_leave_the_windows_bundle(bundle, tmp_path):
    """Microsoft's compiler linked parts of its runtime into pip's launchers: they and the commands
    made from them go; Python and Qt WebEngine's process stay."""
    kept = ["bin/python.exe", "bin/pythonw.exe", "bin/QtWebEngineProcess.exe", "bin/libstdc++-6.dll"]
    removed = ["bin/tqdm.exe", "lib/python3.14/site-packages/pip/_vendor/distlib/t64.exe"]
    for relative in kept + removed:
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_bytes(b"x")
    assert sorted(bundle.prune_unused(tmp_path)) == sorted(removed)
    assert all((tmp_path / relative).is_file() for relative in kept)


@pytest.mark.skipif(sys.platform == "win32", reason="reads the shell scripts, one platform is enough")
def test_every_compiled_package_is_built_from_a_pinned_source():
    """build_wheels.sh builds each package from the digest in constraints-hashes.txt: the name must be pinned."""
    script = (_PACKAGING / "windows" / "gcc" / "build_wheels.sh").read_text(encoding="utf-8")
    names = [line.split("build ", 1)[1].split()[0] for line in script.splitlines()
             if line.startswith("build ") or '" build ' in line]
    names += re.findall(r'"\^(\w+)==', script)  # NumPy: unpacked and patched first
    pinned = (_PACKAGING / "constraints-hashes.txt").read_text(encoding="utf-8").lower()
    assert {"numpy", "pandas", "matplotlib", "sgp4", "pyerfa"} <= set(names)
    assert [name for name in names if f"\n{name.lower()}==" not in pinned] == []


def test_every_qt_module_the_app_imports_is_in_the_stack(stack):
    """The stack holds only the Qt modules in its list: each one the app imports must be there, and none that
    Qt offers under the GPL alone (legal decision D9)."""
    package = Path(__file__).resolve().parents[1] / "spacemissionstudio"
    imported = {name for source in package.rglob("*.py")
                for name in re.findall(r"PySide6\.(Qt\w+)", source.read_text(encoding="utf-8"))}
    assert imported <= set(stack.QT_MODULES)
    assert not {"QtGraphs", "QtQuick3D", "QtHttpServer", "QtNetworkAuth"} & set(stack.QT_MODULES)


def test_the_source_package_comes_from_pacmans_record(stack, tmp_path):
    """Several packages come from one source: libgomp from gcc. A ":" in a version is a "~" in the file name."""
    for name, version, text in (("libgomp", "16.2.0-1", "%NAME%\nlibgomp\n\n%BASE%\nmingw-w64-gcc\n"),
                                ("x", "1:2.0-3", "%NAME%\nx\n")):
        folder = stack.database_folder(name, version)
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "desc").write_text(text, encoding="utf-8")
    assert stack.source_archive(tmp_path, "libgomp", "16.2.0-1") == "mingw-w64-gcc-16.2.0-1.src.tar.zst"
    assert stack.source_archive(tmp_path, "x", "1:2.0-3") == "x-1~2.0-3.src.tar.zst"


def test_pip_finds_qt_for_python_in_the_stack(stack, tmp_path):
    """MSYS2 packages PySide6 without Python metadata: pip refused to install the app into the stack."""
    from importlib import metadata

    written = stack.write_metadata(tmp_path, "PySide6", {"version": "6.12.1-2", "url": "https://example.org"})
    found, = metadata.distributions(path=[str(tmp_path)])
    assert (found.metadata["Name"], found.version) == ("PySide6", "6.12.1")
    assert [path.name for path in written] == ["INSTALLER", "METADATA"]


def test_the_install_script_installs_what_the_setup_program_does(bundle):
    """``install.ps1`` reads the archive and Basilisk's requirement from ``bundle_python.py``. The archive has
    Basilisk without the packages it needs: the script left them out, and the app did not start (no pooch)."""
    script = (_PACKAGING / "install.ps1").read_text(encoding="utf-8")
    builds = (_PACKAGING / "bundle_python.py").read_text(encoding="utf-8")
    patterns = re.findall(r"\[regex\]::Match\(\$Builds, '([^']+)'\)", script)
    archive, basilisk = (re.search(pattern, builds) for pattern in patterns)
    url, sha256 = bundle.PYTHON_BUILDS["windows"]
    assert ("".join(re.findall('"([^"]*)"', archive.group(1))), archive.group(2)) == (url, sha256)
    assert basilisk.group(1) == bundle.BASILISK_REQUIREMENT
    assert re.search(r"-Path \$RequirementFile -Value \$Basilisk, ", script)


def _bundled_app(root: Path) -> Path:
    """An empty bundled app under ``root``; the folder that gets its C++ libraries."""
    package = root / "lib" / "python3.14" / "site-packages" / "spacemissionstudio"
    package.mkdir(parents=True)
    return package / "_native"


def test_the_bundle_takes_every_cpp_library_and_tries_it(bundle, tmp_path, monkeypatch):
    """The five libraries of ``build_core.sh`` go into the app, and the bundled Python must load them (WIN-9)."""
    built = re.search(r"^for name in ([\w ]+); do$", (_PACKAGING / "build_core.sh").read_text(encoding="utf-8"), re.M)
    names = sorted(built.group(1).split())
    assert names == [f"lib{name}" for name in bundle.NATIVE_LIBRARIES]
    folder, target = tmp_path / "built", _bundled_app(tmp_path / "py")
    folder.mkdir()
    for name in names:
        (folder / f"{name}.dll").write_bytes(name.encode())
    tried = []
    monkeypatch.setattr(bundle, "run_python", lambda python, code: tried.append((python, code)))
    added = bundle.add_native_libraries(Path("python"), tmp_path / "py", folder)
    assert sorted(path.name for path in target.iterdir()) == [f"{name}.dll" for name in names]
    assert added == [f"lib/python3.14/site-packages/spacemissionstudio/_native/{name}.dll" for name in names]
    assert tried == [(Path("python"), bundle._NATIVE_CHECK)]
    (folder / f"{names[0]}.dll").unlink()
    with pytest.raises(FileNotFoundError):
        bundle.add_native_libraries(Path("python"), tmp_path / "py", folder)


@pytest.mark.parametrize("name, module, check", [("ground_link", "sms_ground_link", "_EXTENSION_CHECK"),
                                                 ("step_modules", "sms_step_modules", "_STEP_CHECK"),
                                                 ("controller", "designedController", "_CONTROLLER_CHECK")])
def test_the_bundle_takes_an_extension_of_basilisk_and_tries_it(bundle, tmp_path, monkeypatch, name, module, check):
    """An extension of Basilisk is a folder; a release before it has none (GL-28, STEP-1, CTL-7)."""
    folder, target = tmp_path / "built", _bundled_app(tmp_path / "py")
    (folder / name).mkdir(parents=True)
    for library in bundle.NATIVE_LIBRARIES:
        (folder / f"lib{library}.dll").touch()
    files = (f"_{module}.pyd", f"{module}.py", "_bsk_compatibility.py")
    for file in files:
        (folder / name / file).write_bytes(file.encode())
    tried = []
    monkeypatch.setattr(bundle, "run_python", lambda python, code: tried.append(code))
    added = bundle.add_native_libraries(Path("python"), tmp_path / "py", folder)
    assert sorted(path.name for path in (target / name).iterdir()) == sorted(files)
    assert added[-1] == f"lib/python3.14/site-packages/spacemissionstudio/_native/{name}"
    assert tried == [bundle._NATIVE_CHECK, getattr(bundle, check)]
    script = (_PACKAGING / "build_core.sh").read_text(encoding="utf-8")
    assert f"build_extension {name} {module}" in script


def test_a_ground_link_that_the_app_cannot_use_stops_the_bundle(bundle, tmp_path, monkeypatch):
    """The app would only say that it has no ground link."""
    from spacemissionstudio.ground_link import extension

    monkeypatch.setenv("SMS_GROUND_LINK_LIBRARY", str(tmp_path))
    monkeypatch.setattr(extension, "extension", extension.extension.__wrapped__)
    with pytest.raises(SystemExit, match="ground link"):
        exec(bundle._EXTENSION_CHECK, {})  # noqa: S102 -- this checkout's own code


def test_step_modules_that_the_app_cannot_use_stop_the_bundle(bundle, tmp_path, monkeypatch):
    """The app would run its Python modules, and be slower without a word."""
    from spacemissionstudio.engine import step_modules

    monkeypatch.setenv("SMS_STEP_MODULES_LIBRARY", str(tmp_path))
    monkeypatch.setattr(step_modules, "extension", step_modules.extension.__wrapped__)
    with pytest.raises(SystemExit, match="C\\+\\+ modules of a run's steps"):
        exec(bundle._STEP_CHECK, {})  # noqa: S102 -- this checkout's own code


def test_a_controller_that_the_app_cannot_use_stops_the_bundle(bundle, tmp_path, monkeypatch):
    """A user would read it only when a run is refused."""
    from spacemissionstudio.engine import controller_extension

    monkeypatch.setenv("SMS_CONTROLLER_LIBRARY", str(tmp_path))
    monkeypatch.setattr(controller_extension, "extension", controller_extension.extension.__wrapped__)
    with pytest.raises(RuntimeError, match="needs the app's module"):
        exec(bundle._CONTROLLER_CHECK, {})  # noqa: S102 -- this checkout's own code


def test_a_torque_rod_module_that_the_app_cannot_use_stops_the_bundle(bundle, monkeypatch):
    """The app would run its Python module, and be slower without a word (decision ROD-2)."""
    from spacemissionstudio.engine import controller_extension

    monkeypatch.setattr(controller_extension, "extension", lambda: None)
    monkeypatch.setattr(controller_extension, "rod_momentum", lambda: None)
    with pytest.raises(SystemExit, match="C module of the torque rods"):
        exec(bundle._CONTROLLER_CHECK, {})  # noqa: S102 -- this checkout's own code


def test_a_cpp_library_that_the_app_cannot_use_stops_the_bundle(bundle, monkeypatch):
    """The app falls back to its Python code without a word on the screen: the check names the library."""
    for name in ("CORE", "PAGES", "PLOTS", "STYLE", "VIEW3D"):
        monkeypatch.setenv(f"SMS_{name}_LIBRARY", "no-such-file")
    with pytest.raises(SystemExit, match="sms_core, sms_pages, sms_plots, sms_style, sms_view3d"):
        exec(bundle._NATIVE_CHECK, {})  # noqa: S102 -- this checkout's own code


@pytest.mark.parametrize("workflow", ["release", "windows-installer"])
def test_both_setup_builds_give_the_bundle_the_cpp_libraries(workflow):
    """Without ``--native`` the setup program is built and works, with the slow pages."""
    text = (_PACKAGING.parents[1] / ".github" / "workflows" / f"spacemissionstudio-{workflow}.yml").read_text(encoding="utf-8")
    assert "uses: ./.github/actions/sms-windows-cpp" in text
    assert "NATIVE: ${{ steps.cpp.outputs.folder }}" in text
    given = {"release": r"--native \$env:NATIVE$", "windows-installer": r"@native$"}  # an older release has none
    assert re.search(r"bundle_python\.py --platform windows .*" + given[workflow], text, re.M)
