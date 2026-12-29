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
import os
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
               f"{_SITE}/bokeh/__init__.py", f"{_SITE}/tornado/web.py",
               f"{_SITE}/pip/_vendor/distlib/t64.exe"]
    kept = [f"{_SITE}/pip/_vendor/distlib/scripts.py", f"{_SITE}/PySide6/Qt/translations/qtwebengine_locales/en-US.pak",
            f"{_SITE}/Basilisk/architecture/messaging/__init__.py", f"{_SITE}/bokeh-3.9.0.dist-info/RECORD"]
    for relative in removed + kept:
        (tmp_path / relative).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / relative).write_text("x", encoding="utf-8")
    assert sorted(bundle.prune_unused(tmp_path)) == sorted(removed)
    assert all((tmp_path / relative).is_file() for relative in kept)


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
    install from it with --require-hashes and build without isolation. The
    tools of the ground link's extension are pinned the same way: the bsk-sdk
    of the pinned Basilisk, and the app's NumPy (GL-28)."""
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
    assert hashes.check(hashes.EXTENSION_CONSTRAINTS, hashes.EXTENSION_HASHED) == []
    versions = {name: hashes.read_pins(path)[name][1] for path in (hashes.CONSTRAINTS, hashes.EXTENSION_CONSTRAINTS)
                for name in ("bsk", "bsk-sdk", "numpy") if name in hashes.read_pins(path)}
    assert versions["bsk"] == versions["bsk-sdk"]
    assert versions["numpy"] == hashes.read_pins(hashes.CONSTRAINTS)["numpy"][1]
    text = (_PACKAGING / "build_core.sh").read_text(encoding="utf-8")
    assert "--require-hashes" in text and "constraints-extension-hashes.txt" in text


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


def test_the_check_of_the_installed_results_pairs_each_template_with_its_record(tmp_path):
    """WIN-8: a setup program added to a published release must give that
    release's results. The check compares each installed template with its
    record, and one without a partner is an error
    (``packaging/check_installed_results.py``)."""
    spec = importlib.util.spec_from_file_location("check_installed_results", _PACKAGING / "check_installed_results.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    installed, records = tmp_path / "templates", tmp_path / "golden"
    for folder, names in ((installed, "ab"), (records, "bc")):
        folder.mkdir()
        for name in names:
            (folder / f"{name}.json").write_text("{}", encoding="utf-8")
    work, unmatched = check.pairs(installed, records)
    assert work == [(installed / "b.json", records / "b.json")]
    assert [line.split(":")[0] for line in unmatched] == ["a.json", "c.json"]
    assert check.pairs(tmp_path / "none", tmp_path / "none") == ([], [f"no template in {tmp_path / 'none'}"])


def test_the_check_of_the_installed_results_reads_the_releases_space_weather(tmp_path, monkeypatch):
    """A package has no space weather (Q-02), and 26 templates stopped without it. The check gives the app the
    files of the release's sources, and stops when one is missing."""
    from spacemissionstudio.engine import spaceweather

    spec = importlib.util.spec_from_file_location("check_installed_results", _PACKAGING / "check_installed_results.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    release = _PACKAGING.parent
    for name in ("BUNDLED_DATA_PATH", "MSFC_BUNDLED_PATH"):
        monkeypatch.setattr(spaceweather, name, tmp_path / getattr(spaceweather, name).name)
    with pytest.raises(FileNotFoundError):
        check.use_space_weather_of(tmp_path)
    check.use_space_weather_of(release)
    folder = release / "spacemissionstudio" / "data" / "spaceweather"
    assert (spaceweather.BUNDLED_DATA_PATH.parent, spaceweather.MSFC_BUNDLED_PATH.parent) == (folder, folder)


def _support_data_root() -> Path:
    from Basilisk.utilities.supportDataTools import dataFetcher

    return Path(dataFetcher.POOCH.abspath)


def test_seeded_support_data_is_used_only_where_it_matches_its_checksum(bundle, tmp_path, monkeypatch):
    """CI-10: a support-data file of the seed (the Actions cache) that
    matches its checksum goes into the build's download cache, so it is not
    downloaded again; one that differs is not used, and is downloaded."""
    from Basilisk.utilities.supportDataTools import dataFetcher

    from spacemissionstudio.engine import kernels

    root, seed, cache = _support_data_root(), tmp_path / "seed", tmp_path / "cache"
    good = [kernels.DataFile.EphemerisData.naif0012, kernels.DataFile.MagneticFieldData.WMM]
    bad = kernels.DataFile.EphemerisData.pck00010
    for data_file in [*good, bad]:
        rel = dataFetcher.relpath(data_file)
        (seed / rel).parent.mkdir(parents=True, exist_ok=True)
        (seed / rel).write_bytes((root / rel).read_bytes())
    with (seed / dataFetcher.relpath(bad)).open("ab") as stream:
        stream.write(b"\n")  # one byte more: not NAIF's file
    cache.mkdir()
    monkeypatch.setenv(bundle.SUPPORT_DATA_SEED, str(seed))
    bundle.seed_support_data(Path(sys.executable), cache)
    copied = sorted(path.name for path in cache.rglob("*") if path.is_file())
    assert copied == sorted(data_file.value for data_file in good)
    for data_file in good:
        rel = dataFetcher.relpath(data_file)
        assert (cache / rel).read_bytes() == (root / rel).read_bytes()


def test_without_a_seed_the_support_data_cache_stays_empty(bundle, tmp_path, monkeypatch):
    """No SMS_SUPPORT_DATA_SEED (a local build): nothing is copied, the
    bundled Python is not even started, and Basilisk downloads everything."""
    monkeypatch.delenv(bundle.SUPPORT_DATA_SEED, raising=False)
    monkeypatch.setattr(bundle, "run_python", lambda *a, **k: pytest.fail("no seed: nothing to run"))
    bundle.seed_support_data(Path("python"), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_the_earth_orientation_seed_is_used_only_when_naif_does_not_answer(bundle, tmp_path, monkeypatch):
    """CI-10: the files come from NAIF when it answers. When every attempt
    fails and a seed is given, the seed's files are installed with a
    warning; with no seed the build stops as before."""
    calls = []

    def run_download(python, code, env=None):
        calls.append("fetch")
        raise bundle.StepFailed("could not fetch https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/\n...")

    def run_python(python, code, env=None):
        calls.append(("seed", env["SMS_SEED_FROM"]))
        return "/py/share/spacemissionstudio/earth_orientation\n"

    monkeypatch.setattr(bundle, "run_download", run_download)
    monkeypatch.setattr(bundle, "run_python", run_python)
    monkeypatch.delenv(bundle.EARTH_ORIENTATION_SEED, raising=False)
    with pytest.raises(bundle.StepFailed, match="naif"):
        bundle.add_earth_orientation(Path("python"))
    monkeypatch.setenv(bundle.EARTH_ORIENTATION_SEED, str(tmp_path))
    assert bundle.add_earth_orientation(Path("python")) == Path("/py/share/spacemissionstudio/earth_orientation")
    assert calls == ["fetch", "fetch", ("seed", str(tmp_path))]
    monkeypatch.setattr(bundle, "run_download", lambda python, code, env=None: "/from/naif\n")
    assert bundle.add_earth_orientation(Path("python")) == Path("/from/naif")


#: The user's own Earth orientation folder (earth_orientation.DEFAULT_DIR before tests/conftest.py moves it
#: into each test's tmp_path): CI's test jobs install the files there (.github/actions/sms-reference-data).
_REAL_EARTH_ORIENTATION_DIR = Path(os.path.expanduser("~")) / ".cache" / "SpaceMissionStudio" / "earth_orientation"


def _earth_orientation_seed(tmp_path: Path) -> Path:
    from spacemissionstudio.engine import earth_orientation

    source = _REAL_EARTH_ORIENTATION_DIR
    if not earth_orientation.installed(source):
        pytest.skip("no Earth orientation files installed (spacemissionstudio earth-orientation --fetch)")
    seed = tmp_path / "seed"
    seed.mkdir()
    for path in [*source.glob("*.bpc"), *source.glob("*.cmt"), source / "manifest.json"]:
        (seed / path.name).write_bytes(path.read_bytes())
    return seed


def test_the_earth_orientation_seed_installs_naif_s_files_with_their_source(bundle, tmp_path):
    """The seed's files are installed byte for byte, each still naming the
    NAIF address it was downloaded from."""
    from spacemissionstudio.engine import earth_orientation

    seed, target = _earth_orientation_seed(tmp_path), tmp_path / "system"
    out = bundle.run_python(Path(sys.executable), bundle._EOP_FROM_SEED,
                            {"SMS_SEED_FROM": str(seed), "SMS_SEED_TO": str(target)})
    assert Path(out.strip()) == target
    seeded = {kernel.sha256: kernel.source for kernel in earth_orientation.installed(seed)}
    installed = earth_orientation.installed(target)
    assert installed and {kernel.sha256: kernel.source for kernel in installed} == seeded
    assert all(kernel.source.startswith("https://naif.jpl.nasa.gov/") for kernel in installed)
    assert not list(target.glob("*.part"))


def test_an_earth_orientation_seed_file_that_differs_stops_the_build(bundle, tmp_path):
    """A seed file whose SHA-256 is not the one its manifest recorded is
    never bundled: the step fails and installs nothing."""
    seed, target = _earth_orientation_seed(tmp_path), tmp_path / "system"
    bpc = sorted(seed.glob("*.bpc"))[0]
    with bpc.open("ab") as stream:
        stream.write(b"\0")
    with pytest.raises(bundle.StepFailed, match="SHA-256"):
        bundle.run_python(Path(sys.executable), bundle._EOP_FROM_SEED,
                          {"SMS_SEED_FROM": str(seed), "SMS_SEED_TO": str(target)})
    assert not list(target.glob("*.bpc")) and not list(target.glob("*.part"))
