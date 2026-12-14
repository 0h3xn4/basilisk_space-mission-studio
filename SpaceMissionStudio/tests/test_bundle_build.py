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

"""The installer bundle build (``packaging/bundle_python.py``), audit
2026-12: a failed step says why and a download step runs again (BLD-08);
the data whose redistribution right is not clear is left out (owner
decision Q-02); files the app never reads are removed and duplicate
shared libraries become links (BLD-12)."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

_PACKAGING = Path(__file__).resolve().parents[1] / "packaging"
_SITE = "lib/python3.14/site-packages"


@pytest.fixture(scope="module")
def bundle():
    sys.path.insert(0, str(_PACKAGING))
    try:
        spec = importlib.util.spec_from_file_location("bundle_python_f10", _PACKAGING / "bundle_python.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(_PACKAGING))


def test_a_failed_step_shows_the_child_s_error_output(bundle):
    """The error names the exit status and ends with what the step wrote
    to stderr, not only a traceback of ``subprocess.run``."""
    code = "import sys\nsys.stderr.write('connection reset by naif.jpl.nasa.gov\\n')\nsys.exit(3)"
    with pytest.raises(bundle.StepFailed) as raised:
        bundle.run_python(Path(sys.executable), code)
    assert "exit status 3" in str(raised.value) and "connection reset by naif.jpl.nasa.gov" in str(raised.value)


def test_a_download_step_runs_again_after_a_failure(bundle, monkeypatch):
    """Two dropped connections, then the download passes: the step's output
    is returned, after two pauses."""
    outcomes = [bundle.StepFailed("drop 1"), bundle.StepFailed("drop 2"), "/site\n"]
    pauses = []

    def run_python(python, code, env=None):
        outcome = outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setattr(bundle, "run_python", run_python)
    assert bundle.run_download(Path("python"), "fetch", sleep=pauses.append) == "/site\n"
    assert pauses == [bundle.DOWNLOAD_PAUSE_S] * 2


def test_a_download_step_that_always_fails_stops_the_build_with_the_last_reason(bundle, monkeypatch):
    """A download step that fails on every retry stops the build and names the last reason (BLD-07)."""
    def run_python(python, code, env=None):
        raise bundle.StepFailed("HTTP 503 from naif.jpl.nasa.gov")

    monkeypatch.setattr(bundle, "run_python", run_python)
    with pytest.raises(bundle.StepFailed, match=r"(?s)HTTP 503.*all 4 attempts failed"):
        bundle.run_download(Path("python"), "fetch", sleep=lambda s: None)


def test_the_data_with_an_unclear_right_is_left_out(bundle, tmp_path):
    """Q-02: Basilisk's gravity fields, albedo maps and atmosphere tables
    leave the bundle; the SPICE kernels and the magnetic model (verified
    rights) stay."""
    support = f"{_SITE}/supportData"
    kept = [f"{support}/EphemerisData/de430.bsp", f"{support}/MagneticFieldData/WMM2025.COF"]
    left = [f"{support}/LocalGravData/GGM03S.txt", f"{support}/LocalGravData/GGM2BData.txt",
            f"{support}/AlbedoData/Mars_ALB_TES_5x5.csv", f"{support}/AtmosphereData/NRLMSISE00Nominal.txt"]
    for relative in kept + left:
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text("x", encoding="utf-8")
    assert bundle.leave_out_unclear_data(tmp_path) == sorted(left)
    assert all((tmp_path / relative).is_file() for relative in kept)
    assert not any((tmp_path / relative).exists() for relative in left)


def test_the_files_the_app_never_reads_are_removed(bundle, tmp_path):
    """BLD-12: Qt's .qm translations, Basilisk's static libraries, bokeh and
    tornado go; Qt WebEngine's locales and Basilisk's modules stay."""
    removed = [f"{_SITE}/PySide6/Qt/translations/qtbase_de.qm", f"{_SITE}/Basilisk/libvizMessage.a",
               f"{_SITE}/bokeh/__init__.py", f"{_SITE}/tornado/web.py"]
    kept = [f"{_SITE}/PySide6/Qt/translations/qtwebengine_locales/en-US.pak",
            f"{_SITE}/Basilisk/architecture/messaging/__init__.py", f"{_SITE}/bokeh-3.9.0.dist-info/RECORD"]
    # The Windows layout in a tree of its own: on a case-insensitive file
    # system "Lib" and "lib" are one folder.
    windows_removed = ["Lib/site-packages/PySide6/translations/qt_fr.qm"]
    for root, files in ((tmp_path / "linux", removed + kept), (tmp_path / "windows", windows_removed)):
        for relative in files:
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_text("x", encoding="utf-8")
    assert sorted(bundle.prune_unused(tmp_path / "linux")) == sorted(removed)
    assert all((tmp_path / "linux" / relative).is_file() for relative in kept)
    assert bundle.prune_unused(tmp_path / "windows") == windows_removed


def test_no_module_of_the_app_imports_what_the_bundle_removes():
    """bokeh and tornado may leave the bundle only while nothing of the app
    imports them (nor Basilisk's AnalysisBaseClass, which imports bokeh)."""
    package = Path(__file__).resolve().parents[1] / "spacemissionstudio"
    pattern = re.compile(r"^\s*(import|from)\s+(bokeh|tornado)\b|AnalysisBaseClass", re.MULTILINE)
    offenders = [str(path) for path in package.rglob("*.py") if pattern.search(path.read_text(encoding="utf-8"))]
    assert offenders == []


@pytest.mark.skipif(sys.platform == "win32", reason="the bundle links libraries on Linux only")
def test_identical_shared_libraries_become_links(bundle, tmp_path):
    """The three copies of each FFmpeg library in PySide6's wheel become one
    file and two links to it; different files with the same size stay."""
    lib = tmp_path / f"{_SITE}/PySide6/Qt/lib"
    lib.mkdir(parents=True)
    for name in ("libavcodec.so", "libavcodec.so.61", "libavcodec.so.61.19.101"):
        (lib / name).write_bytes(b"codec" * 100)
    (lib / "libfoo.so.1").write_bytes(b"a" * 500)
    (lib / "libbar.so.1").write_bytes(b"b" * 500)
    linked = bundle.link_duplicate_libraries(tmp_path)
    assert [Path(p).name for p in linked] == ["libavcodec.so", "libavcodec.so.61"]
    assert (lib / "libavcodec.so").is_symlink() and (lib / "libavcodec.so").readlink() == Path("libavcodec.so.61.19.101")
    assert (lib / "libavcodec.so.61").read_bytes() == b"codec" * 100
    assert not (lib / "libfoo.so.1").is_symlink() and not (lib / "libbar.so.1").is_symlink()


def test_the_hashed_build_tools_are_the_pinned_ones():
    """BLD-06: constraints-build-hashes.txt holds exactly the pins of
    constraints-build.txt, each with a SHA-256; build_wheel.sh and .ps1
    install from it with --require-hashes and build without isolation."""
    sys.path.insert(0, str(_PACKAGING))
    try:
        spec = importlib.util.spec_from_file_location("hash_constraints_f10", _PACKAGING / "hash_constraints.py")
        hashes = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(hashes)
    finally:
        sys.path.remove(str(_PACKAGING))
    assert hashes.check(hashes.BUILD_CONSTRAINTS, hashes.BUILD_HASHED) == []
    assert {"build", "setuptools"} <= set(hashes.read_pins(hashes.BUILD_CONSTRAINTS))
    for script in ("build_wheel.sh", "build_wheel.ps1"):
        text = (_PACKAGING / script).read_text(encoding="utf-8")
        assert "--require-hashes" in text and "constraints-build-hashes.txt" in text and "--no-isolation" in text


def test_the_installed_data_check_wants_exactly_the_left_out_files_missing():
    """The release workflows check an installed package offline: every
    support file is there except those left out under Q-02, and a left-out
    file that is there anyway is an error too
    (``packaging/check_installed_data.py``)."""
    spec = importlib.util.spec_from_file_location("check_installed_data_f10", _PACKAGING / "check_installed_data.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)

    def status(name, available):
        return type("S", (), {"filename": name, "available": available, "path": f"/p/{name}",
                              "error": None if available else "not found via pooch"})()

    left_out = {"GGM03S.txt"}
    assert check.problems([status("de430.bsp", True), status("GGM03S.txt", False)], left_out) == []
    missing = check.problems([status("de430.bsp", False), status("GGM03S.txt", False)], left_out)
    assert len(missing) == 1 and "de430.bsp is not in the package" in missing[0]
    left_in = check.problems([status("de430.bsp", True), status("GGM03S.txt", True)], left_out)
    assert len(left_in) == 1 and "GGM03S.txt was left out" in left_in[0]
