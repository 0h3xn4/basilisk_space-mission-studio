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
"""The licence gate of the packages (packaging/legal/licences.py): SPDX expressions, the SBOM of a
small tree, and each way the check fails (milestone M1 of docs/legal/PHASE1_PLAN.md)."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "packaging" / "legal" / "licences.py"
ALLOWED = {"MIT", "ISC", "Apache-2.0", "BSD-3-Clause", "OFL-1.1"}


@pytest.fixture(scope="module")
def licences():
    """The tool as a module (it is a script, not a package)."""
    spec = importlib.util.spec_from_file_location("smstudio_licences", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_dist(root: Path, name: str, version: str, metadata_extra: str = "", licence_file: bool = True) -> None:
    """A minimal installed distribution: its dist-info and one module."""
    info = root / f"{name}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\n{metadata_extra}\n")
    files = [f"{name}/__init__.py", f"{name}-{version}.dist-info/METADATA", f"{name}-{version}.dist-info/RECORD"]
    (root / name).mkdir()
    (root / name / "__init__.py").write_text("")
    if licence_file:
        (info / "LICENSE").write_text("Permission is hereby granted ...")
        files.append(f"{name}-{version}.dist-info/LICENSE")
    (info / "RECORD").write_text("".join(f"{f},,\n" for f in files))


@pytest.mark.parametrize("expression, allowed", [
    ("MIT", True), ("MIT AND ISC", True), ("MIT AND GPL-2.0-only", False), ("GPL-2.0-only OR MIT", True),
    ("GPL-2.0-only OR AGPL-3.0-only", False), ("(MIT OR ISC) AND Apache-2.0", True),
    ("(GPL-3.0-only OR ISC) AND LGPL-2.1-only", False), ("MIT WITH Unknown-exception", False), ("", False),
    ("MIT AND", False),
])
def test_spdx_expressions_follow_the_allowlist(licences, expression, allowed):
    """AND needs both sides, OR needs one, WITH needs the exception to be allowed too; broken text fails."""
    assert licences.spdx_allowed(expression, ALLOWED) is allowed


def test_a_known_licence_passes(licences, tmp_path):
    """A distribution with a licence expression and a licence file passes with no problem."""
    make_dist(tmp_path, "goodpkg", "1.0", "License-Expression: MIT\n")
    sbom = licences.build_sbom(tmp_path, "t")
    assert licences.check(sbom, tmp_path, None) == []


def test_a_distribution_without_a_licence_fails(licences, tmp_path):
    """No expression, no usable classifier, no override: the gate fails and names the package."""
    make_dist(tmp_path, "mystery", "2.0", "Classifier: License :: OSI Approved :: BSD License\n")
    problems = licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None)
    assert any("mystery@2.0: no known licence" in p for p in problems)


def test_a_licence_off_the_allowlist_fails(licences, tmp_path):
    """A licence the project has not decided to redistribute fails the gate."""
    make_dist(tmp_path, "copyleft", "1.0", "License-Expression: AGPL-3.0-only\n")
    problems = licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None)
    assert any("AGPL-3.0-only" in p and "not on the allowlist" in p for p in problems)


def test_a_missing_licence_text_fails(licences, tmp_path):
    """A licence is not enough: the text must be in the package, or its source declared."""
    make_dist(tmp_path, "notext", "1.0", "License-Expression: MIT\n", licence_file=False)
    problems = licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None)
    assert any("notext@1.0: no licence text" in p for p in problems)


def test_a_file_nobody_owns_fails(licences, tmp_path):
    """A stray file in the tree is reported: nothing ships without a component that owns it."""
    make_dist(tmp_path, "goodpkg", "1.0", "License-Expression: MIT\n")
    (tmp_path / "stray.bin").write_bytes(b"x")
    problems = licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None)
    assert problems == ["unclaimed file (no component owns it): stray.bin"]


def test_bytecode_is_not_a_stray_file(licences, tmp_path):
    """Compiled caches are build by-products, not licensed files."""
    make_dist(tmp_path, "goodpkg", "1.0", "License-Expression: MIT\n")
    cache = tmp_path / "goodpkg" / "__pycache__"
    cache.mkdir()
    (cache / "x.cpython-314.pyc").write_bytes(b"x")
    assert licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None) == []


def test_the_notices_file_must_name_every_component(licences, tmp_path):
    """A notices file that leaves a component out fails; the generated one passes."""
    make_dist(tmp_path, "goodpkg", "1.0", "License-Expression: MIT\n")
    sbom = licences.build_sbom(tmp_path, "t")
    notices = tmp_path / "NOTICES"
    notices.write_text("nothing here")
    assert any("not named" in p for p in licences.check(sbom, tmp_path, notices))
    licences.write_notices(sbom, tmp_path, notices)
    assert licences.check(sbom, tmp_path, notices) == []
    assert "Permission is hereby granted" in notices.read_text()


def test_open_redistribution_fails_unless_allowed_or_waived(licences):
    """Data whose redistribution right is still open stops the gate (owner
    decision Q-02, audit 2026-12); --allow-open makes it a warning again,
    and a recorded decision (waived_by) clears it."""
    props = [{"name": "smstudio:text-source", "value": "docs"},
             {"name": "smstudio:redistribution-status", "value": "open"}]
    sbom = {"components": [{
        "bom-ref": "dataset@1", "name": "dataset", "version": "1", "licenses": [{"expression": "MIT"}],
        "properties": props,
    }], "properties": []}
    assert licences.check(sbom, None, None)[0].startswith("dataset@1: redistribution right still open")
    soft = licences.check(sbom, None, None, allow_open=True)
    assert soft and soft[0].startswith("WARN")
    props.append({"name": "smstudio:waived-by", "value": "docs/DECISIONS.md D-X"})
    assert licences.check(sbom, None, None) == []


def test_the_files_of_unclear_data_sets_are_found(licences, tmp_path):
    """``unclear_data_files`` names every file of a data set whose right is
    open or restricted (components.json), and nothing else: the packages
    leave exactly these out."""
    for name in ("python/lib/site-packages/supportData/LocalGravData/GGM03S.txt",
                 "python/lib/site-packages/supportData/AtmosphereData/EarthGRAMNominal.txt",
                 "python/lib/site-packages/supportData/AlbedoData/Earth_ALB_2018_CERES_All_5x5.csv",
                 "python/lib/site-packages/supportData/EphemerisData/de430.bsp",
                 "python/lib/site-packages/spacemissionstudio/data/spaceweather/SW-All.txt",
                 "python/lib/site-packages/spacemissionstudio/data/spaceweather/README.md"):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("x")
    unclear = licences.unclear_data_files(tmp_path)
    assert sorted(Path(f).name for f in unclear) == ["EarthGRAMNominal.txt", "Earth_ALB_2018_CERES_All_5x5.csv",
                                                "GGM03S.txt", "SW-All.txt"]


def test_a_restricted_data_set_fails_until_a_decision_is_recorded(licences):
    """A provider that forbids redistribution without permission stops the gate."""
    props = [{"name": "smstudio:text-source", "value": "docs"},
             {"name": "smstudio:redistribution-status", "value": "restricted"}]
    sbom = {"components": [{"bom-ref": "file@1", "name": "file", "version": "1", "licenses": [{"expression": "MIT"}],
                            "properties": props}], "properties": []}
    assert any("does not allow redistribution" in p for p in licences.check(sbom, None, None))
    props.append({"name": "smstudio:waived-by", "value": "docs/DECISIONS.md D-X"})
    assert licences.check(sbom, None, None) == []


def test_the_committed_data_files_are_consistent(licences):
    """Every id used in components.json is on the allowlist, and every declared text file exists."""
    allowed = licences.load_allowlist()
    for entry in licences.load_json("components.json")["components"]:
        assert licences.spdx_allowed(entry["licence"], allowed), entry["name"]
    texts = {path.name for path in (TOOL.parent / "texts").rglob("*.txt")}
    # The build of the Windows stack takes this one from the library's source archive.
    assert "LICENSE.libtiff.txt" in (TOOL.parents[1] / "windows/gcc/build_wheels.sh").read_text("utf-8")
    texts.add("LICENSE.libtiff.txt")
    for entry in licences.load_json("components.json")["components"]:
        for pattern in entry.get("licence_match", []):
            if pattern.startswith("licenses/"):
                assert Path(pattern).name in texts, pattern
    json.loads((TOOL.parent / "overrides.json").read_text())


def test_every_windows_library_has_an_allowed_licence(licences):
    """packaging/legal/msys2.json: each licence is on the allowlist, and says what was read."""
    allowed = licences.load_allowlist()
    packages = licences.load_json("msys2.json")["packages"]
    assert len(packages) > 50
    for name, entry in packages.items():
        assert licences.spdx_allowed(entry["licence"], allowed), name
        assert entry["evidence"], name


def test_gccs_exception_does_not_allow_the_gpl_alone(licences):
    """GCC's runtime libraries may go with any program; other GPL-3.0 code may not (decision WIN-5)."""
    allowed = licences.load_allowlist()
    assert licences.spdx_allowed("GPL-3.0-or-later WITH GCC-exception-3.1", allowed)
    assert not licences.spdx_allowed("GPL-3.0-or-later", allowed)
    assert not licences.spdx_allowed("GPL-3.0-or-later WITH Classpath-exception-2.0", allowed)


def test_a_windows_library_without_an_entry_fails_the_gate(licences, tmp_path):
    """The gate reads STACK.json: a library in msys2.json passes, an unknown one has no known licence."""
    (tmp_path / "bin").mkdir()
    (tmp_path / "licenses/msys2/zlib").mkdir(parents=True)
    records = []
    for name in ("zlib", "brand-new"):
        (tmp_path / "bin" / f"{name}.dll").write_bytes(b"MZ")
        (tmp_path / "licenses/msys2" / name).mkdir(exist_ok=True)
        (tmp_path / "licenses/msys2" / name / "LICENSE").write_text("text", encoding="utf-8")
        records.append({"name": licences.MSYS2_PREFIX + name, "version": "1-1", "licence": "spdx:Zlib", "url": "",
                        "files": [f"bin/{name}.dll"], "licence_files": [f"licenses/msys2/{name}/LICENSE"]})
    (tmp_path / "STACK.json").write_text(json.dumps({"packages": records, "python": []}), encoding="utf-8")
    sbom = licences.build_sbom(tmp_path, "t")
    problems = licences.check(sbom, tmp_path, None)
    assert [p for p in problems if "brand-new" in p and "no known licence" in p]
    assert not [p for p in problems if "zlib" in p or "STACK.json" in p]


@pytest.mark.parametrize("folder_name, module", [("ground_link", "sms_ground_link"), ("step_modules", "sms_step_modules"),
                                                 ("controller", "designedController"),
                                                 ("controller", "rodMomentumManagement")])
def test_each_extension_of_basilisk_has_an_owner_in_the_windows_setup(licences, tmp_path, folder_name, module):
    """The setup's bundle has the extension before the gate looks: each of its files belongs to one entry, whose
    licences are allowed (GL-28, STEP-1, CTL-7, ROD-2)."""
    folder = tmp_path / "lib/python3.14/site-packages/spacemissionstudio/_native" / folder_name
    folder.mkdir(parents=True)
    for name in (f"_{module}.pyd", f"{module}.py", "_bsk_compatibility.py"):
        (folder / name).write_bytes(b"MZ")
    (tmp_path / "STACK.json").write_text(json.dumps({"packages": [], "python": []}), encoding="utf-8")
    problems = licences.check(licences.build_sbom(tmp_path, "t"), tmp_path, None)
    assert not [problem for problem in problems if module in problem or "_bsk_" in problem]


def test_the_sources_to_offer_are_those_of_the_lgpl_libraries(licences, tmp_path):
    """The LGPL asks for the source of the library with the binary: each source package once."""
    packages = [{"name": licences.MSYS2_PREFIX + name, "source": source} for name, source in
                (("qt6-base", "qt.src.tar.zst"), ("pyside6", "pyside.src.tar.zst"), ("shiboken6", "pyside.src.tar.zst"),
                 ("zlib", "zlib.src.tar.zst"))]
    (tmp_path / "STACK.json").write_text(json.dumps({"packages": packages}), encoding="utf-8")
    assert licences.stack_sources(tmp_path) == ["pyside.src.tar.zst", "qt.src.tar.zst"]


def test_a_file_replaced_by_a_link_stays_claimed_by_its_distribution(licences, tmp_path):
    """The bundle replaces identical copies of a library with links
    (BLD-12); the distribution's RECORD still claims the link by name, so
    the gate does not call it unclaimed."""
    site = tmp_path / "lib" / "site-packages"
    info = site / "pkg-1.0.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text("Name: pkg\nVersion: 1.0\nLicense-Expression: MIT\n", encoding="utf-8")
    (site / "libx.so.1.2").write_bytes(b"x")
    (site / "libx.so").symlink_to("libx.so.1.2")
    (info / "RECORD").write_text("libx.so.1.2,,\nlibx.so,,\npkg-1.0.dist-info/METADATA,,\npkg-1.0.dist-info/RECORD,,\n",
                                encoding="utf-8")
    sbom = licences.build_sbom(tmp_path, "t")
    assert not [p for p in sbom["properties"] if p["name"] == "smstudio:unclaimed"]


BSK_TEXTS = TOOL.parent / "texts" / "basilisk-2.13.0"
#: What the Linux and the Windows wheels of bsk and bsk-opnav 2.13.0 hold of other projects
#: (opened 2026-12-27): MuJoCo's own files, and the modules that the other libraries are linked into.
_BSK_TREES = {
    "linux": ["bsk.libs/libmujoco-23496b02.so.3.17.0", "Basilisk/libarchitectureLib.so",
              "Basilisk/simulation/_vizInterface.so", "Basilisk/simulation/_simulationCoreNative.so",
              "Basilisk/topLevelModules/_pyswice.so", "Basilisk/_opNavNative.so",
              "Basilisk/fswAlgorithms/_mrpPDRust.so"],
    "windows": ["Basilisk/mujoco.dll", "Basilisk/mujoco_plugin/sensor.dll", "Basilisk/architecturelib.dll",
                "Basilisk/simulation/_vizInterface.pyd", "Basilisk/simulation/_simulationCoreNative.pyd",
                "Basilisk/topLevelModules/_pyswice.pyd", "Basilisk/_opNavNative.pyd",
                "Basilisk/fswAlgorithms/_mrpPDRust.pyd"],
    "windows, GCC": ["Basilisk/libmujoco.dll", "Basilisk/mujoco_plugin/libsensor.dll",
                     "Basilisk/simulation/_vizInterface.pyd", "Basilisk/simulation/_simulationCoreNative.pyd",
                     "Basilisk/topLevelModules/_pyswice.pyd", "Basilisk/_opNavNative.pyd"],
}


@pytest.mark.parametrize("system", sorted(_BSK_TREES))
def test_the_libraries_inside_basilisk_have_their_notices(licences, monkeypatch, tmp_path, system):
    """Basilisk's wheels list these files as their own, so the gate alone does not miss them
    (decision LIC-1): each library is a component, and each text of the bundle belongs to one. The
    build with GCC has no Rust modules, and its CFITSIO is a package of the stack (LIC-2)."""
    monkeypatch.syspath_prepend(str(TOOL.parents[1]))
    import bundle_python
    gcc = system == "windows, GCC"
    if gcc:
        (tmp_path / licences.STACK_FILE).write_text('{"packages": []}', encoding="utf-8")
    for name in _BSK_TREES[system]:
        path = tmp_path / "site-packages" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x")
    (tmp_path / "licenses").mkdir()
    for text in bundle_python.basilisk_texts("windows" if gcc else "linux"):
        (tmp_path / "licenses" / text.name).write_bytes(text.read_bytes())
    sbom = licences.build_sbom(tmp_path, "t")
    names = {component["name"].split(" (")[0] for component in sbom["components"]}
    assert names == {"MuJoCo", "CSPICE toolkit", "Eigen", "Protocol Buffers for C++", "ZeroMQ libzmq", "cppzmq",
                     "OpenCV", "FlatBuffers", "libjpeg", "libpng", "zlib", "Abseil"} | (
                         {"Windows build record"} if gcc else {"CFITSIO", "Rust standard library and crates"})
    unclaimed = {p["value"] for p in sbom["properties"] if p["name"] == "smstudio:unclaimed"}
    assert not [name for name in unclaimed if name.startswith("licenses/")]
    licences.write_notices(sbom, tmp_path, tmp_path / "NOTICES.txt")
    notices = (tmp_path / "NOTICES.txt").read_text(encoding="utf-8")
    assert "based in part on the work of the Independent JPEG Group" in notices and "TinyXML2" in notices


def test_the_basilisk_texts_are_of_the_pinned_version():
    """Another version of bsk can hold other libraries: its wheels are read again, then the folder renamed."""
    pins = (TOOL.parents[1] / "constraints.txt").read_text(encoding="utf-8").splitlines()
    version = BSK_TEXTS.name.removeprefix("basilisk-")
    assert BSK_TEXTS.is_dir() and f"bsk=={version}" in pins and f"bsk-opnav=={version}" in pins


@pytest.mark.requires_basilisk
def test_no_library_file_of_the_installed_basilisk_is_without_an_entry(licences):
    """Each file that the wheel tool put into ``bsk.libs`` belongs to a declared component. Microsoft's
    C++ runtime in the Windows wheels is left out: decision D10 names only ``vcruntime140*.dll``."""
    distribution = importlib.metadata.distribution("bsk")
    files = [f.as_posix() for f in distribution.files or [] if f.parts[0] == "bsk.libs"]
    files = [f for f in files if not Path(f).name.startswith(("msvcp140", "concrt140", "vcruntime140", ".load-order"))]
    claimed = {f for component in licences.declared_components(files) for f in component["claims"]}
    assert set(files) == claimed
