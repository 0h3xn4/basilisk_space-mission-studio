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
"""The project file's export (spacemissionstudio.project_file, backlog
PROJ-01): the scenarios of one folder, every file they name, their change
history, the plugins and the reference data's SHA-256 in a manifest, and
the last runs only on request."""

import hashlib
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest

import spacemissionstudio
from spacemissionstudio import history, project_file
from spacemissionstudio.engine import run_store
from spacemissionstudio.engine.results import ResultSet, TimeSeries
from spacemissionstudio.schema.scenario import CURRENT_SCHEMA_VERSION

TEMPLATES = Path(spacemissionstudio.__file__).resolve().parent / "scenarios" / "templates"
REFERENCE = {"sha256": "0" * 64, "files": 0}  # the installed data is not read in these tests
TEMPLATE_43 = "43_3d_model_cylinders_spheres_and_mesh.json"


def _entries(path: Path) -> tuple[dict, dict[str, bytes]]:
    with zipfile.ZipFile(path) as zf:
        return json.loads(zf.read(project_file.MANIFEST)), {n: zf.read(n) for n in zf.namelist()}


def _folder(tmp_path: Path, *names: str) -> Path:
    folder = tmp_path / "mission"
    folder.mkdir()
    for name in names:
        shutil.copy2(TEMPLATES / name, folder / name)
    return folder


def test_the_template_folder_exports_with_every_file_and_its_sha256(tmp_path):
    """Every template is in the archive as it is on disk, and the manifest
    lists each file of the archive with its size and SHA-256."""
    out = tmp_path / "templates.smsproj"
    report = project_file.export_project(TEMPLATES, out, reference_data=REFERENCE)
    templates = sorted(p.name for p in TEMPLATES.glob("*.json"))
    assert report.scenarios == templates and report.skipped == [] and report.missing == []
    manifest, members = _entries(out)
    assert manifest["format"] == project_file.FORMAT and manifest["schema_version"] == 1
    assert manifest["app_version"] == spacemissionstudio.__version__
    assert manifest["scenario_schema_version"] == CURRENT_SCHEMA_VERSION
    assert manifest["reference_data"] == REFERENCE and manifest["results_included"] is False
    assert [s["file"] for s in manifest["scenarios"]] == templates
    listed = {entry["path"]: entry for entry in manifest["files"]}
    assert set(listed) == set(members) - {project_file.MANIFEST}
    assert report.files == len(listed)
    for name, entry in listed.items():
        assert entry["sha256"] == hashlib.sha256(members[name]).hexdigest(), name
        assert entry["size_bytes"] == len(members[name]), name
    assert not any(name.startswith(f"{project_file.RESULTS}/") for name in members)


def test_a_templates_own_mesh_goes_under_the_folder_and_the_scenario_names_it(tmp_path):
    """Save As's copy rule (SAF-3): template 43's ``../meshes/...`` file is
    archived at ``meshes/...``, and the archived scenario names that place."""
    out = tmp_path / "t.smsproj"
    project_file.export_project(TEMPLATES, out, reference_data=REFERENCE)
    manifest, members = _entries(out)
    assert "meshes/43_synthetic_camera.obj" in members
    scenario = json.loads(members[TEMPLATE_43])
    paths = [mesh["path"] for sc in scenario["spacecraft"] if sc.get("model") for mesh in sc["model"]["meshes"]]
    assert "meshes/43_synthetic_camera.obj" in paths
    entry = next(e for e in manifest["files"] if e["path"] == TEMPLATE_43)
    assert entry["rewritten"] is True
    original = next(e for e in manifest["files"] if e["path"] == "01_two_body_circular_orbit.json")
    assert members["01_two_body_circular_orbit.json"] == (TEMPLATES / "01_two_body_circular_orbit.json").read_bytes()
    assert "rewritten" not in original


def test_the_history_the_configuration_and_files_outside_the_folder_are_kept(tmp_path):
    """A scenario's change history goes beside it; a configuration named
    by an absolute path goes under ``external/`` with the reference it
    stands for; an MSFC file that is not found is listed as missing; a JSON file
    that is not a scenario is skipped with the reason."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json", "02_elliptical_orbit_with_perturbations.json")
    elsewhere = tmp_path / "shared" / "project.yaml"
    elsewhere.parent.mkdir()
    elsewhere.write_text("format: 1\nparameters: {}\n", encoding="utf-8")
    first = folder / "01_two_body_circular_orbit.json"
    data = json.loads(first.read_text(encoding="utf-8"))
    data["config_file"] = str(elsewhere)
    first.write_text(json.dumps(data, indent=2), encoding="utf-8")
    second = folder / "02_elliptical_orbit_with_perturbations.json"
    data = json.loads(second.read_text(encoding="utf-8"))
    data["space_weather"]["msfc_file_path"] = "space-weather/not-there.txt"
    second.write_text(json.dumps(data, indent=2), encoding="utf-8")
    history.append(first, [{"format": 1, "time_utc": "2026-12-07T00:00:00Z", "author": "a", "source": "app",
                            "kind": "created", "path": "", "old": None, "new": "x", "reason": ""}])
    (folder / "notes.json").write_text("[1, 2]", encoding="utf-8")

    report = project_file.export_project(folder, reference_data=REFERENCE)
    assert report.path == folder / "mission.smsproj"
    assert report.missing == ["02_elliptical_orbit_with_perturbations.json: space-weather/not-there.txt "
                              "(space_weather.msfc_file_path)"]
    assert [line.split(":")[0] for line in report.skipped] == ["notes.json"]
    manifest, members = _entries(report.path)
    assert members["01_two_body_circular_orbit.history.jsonl"] == history.history_path(first).read_bytes()
    assert manifest["scenarios"][0]["history"] == "01_two_body_circular_orbit.history.jsonl"
    external = [e for e in manifest["files"] if e["path"].startswith("external/")]
    assert len(external) == 1 and external[0]["path"].endswith("/project.yaml")
    assert external[0]["reference"] == str(elsewhere) and external[0]["role"] == "config_file"
    assert manifest["missing"] == report.missing


def test_the_last_run_is_included_only_when_asked(tmp_path):
    """Off by default (the owner, 2026-11-30); on request, the newest
    finished run of each scenario from the run store."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json")
    name = json.loads((folder / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"))["name"]
    runs = tmp_path / "runs"
    t = np.arange(0.0, 120.0, 60.0)  # [s]
    path = folder / "01_two_body_circular_orbit.json"
    for number, hour, source in ((1, 9, path), (2, 10, path), (3, 11, tmp_path / "elsewhere.json")):
        result = ResultSet(name)
        result.add(TimeSeries("sat.position_N", t, ("x", "y", "z"), np.zeros((t.size, 3)), "m"))
        # Run 3 is of another file with the same scenario name: not this scenario's (audit HF-06).
        run_store.save(runs, number, {"name": name}, result, "2030-01-01T00:00:00", datetime(2026, 12, 7, hour),
                       scenario_path=str(source))
    without = project_file.export_project(folder, tmp_path / "a.smsproj", runs_root=runs, reference_data=REFERENCE)
    assert without.results == []
    report = project_file.export_project(folder, tmp_path / "b.smsproj", include_results=True, runs_root=runs,
                                         reference_data=REFERENCE)
    assert report.results == ["01_two_body_circular_orbit.json"]
    manifest, members = _entries(report.path)
    results = manifest["scenarios"][0]["results"]
    assert results["number"] == 2 and manifest["results_included"] is True
    assert sorted(results["files"]) == ["results/01_two_body_circular_orbit/run.json",
                                        "results/01_two_body_circular_orbit/series.npz",
                                        "results/01_two_body_circular_orbit/trace.json"]  # TR-37
    assert set(results["files"]) <= set(members)


def test_a_folder_without_scenarios_or_a_wrong_name_is_refused(tmp_path):
    """Nothing is written for a folder without a scenario, or for a file
    name without the ``.smsproj`` extension."""
    (tmp_path / "empty").mkdir()
    with pytest.raises(project_file.ProjectFileError, match="no scenario"):
        project_file.export_project(tmp_path / "empty", reference_data=REFERENCE)
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json")
    with pytest.raises(project_file.ProjectFileError, match=r"\.smsproj"):
        project_file.export_project(folder, tmp_path / "x.zip", reference_data=REFERENCE)
    assert list(tmp_path.glob("*.zip")) == [] and list((tmp_path / "empty").iterdir()) == []


def test_the_manifest_reads_back_and_a_zip_without_it_is_refused(tmp_path):
    """read_manifest returns what the export wrote; another ZIP is no project file."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json")
    report = project_file.export_project(folder, reference_data=REFERENCE)
    assert project_file.read_manifest(report.path)["scenarios"][0]["file"] == "01_two_body_circular_orbit.json"
    other = tmp_path / "other.smsproj"
    with zipfile.ZipFile(other, "w") as zf:
        zf.writestr("a.txt", "a")
    with pytest.raises(project_file.ProjectFileError, match="not a project file"):
        project_file.read_manifest(other)


def test_the_reference_data_digest_is_a_sha256_of_the_inventory():
    """The manifest's reference data record: a SHA-256 and the number of
    files it covers, the same on a second call."""
    first = project_file.reference_data_digest()
    assert len(first["sha256"]) == 64 and isinstance(first["files"], int)
    assert project_file.reference_data_digest() == first


# The import (backlog PROJ-02).

PLUGINS_HERE: list = []  # no plugin loaded in these tests


def _rewrite(source: Path, target: Path, change) -> None:
    """Copy the archive ``source`` to ``target``, passing each member
    through ``change(name, data) -> [(name, data), ...]``."""
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            for name, data in change(info.filename, zin.read(info)):
                zout.writestr(name, data)


def _project(tmp_path: Path) -> tuple[Path, Path, Path]:
    """A folder with two templates, a history and a configuration outside
    it, exported; returns (folder, archive, the outside file). Template
    43's ``../meshes/`` file is outside this folder too."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json", TEMPLATE_43)
    elsewhere = tmp_path / "shared" / "project.yaml"
    elsewhere.parent.mkdir()
    elsewhere.write_text("format: 1\nparameters: {}\n", encoding="utf-8")
    first = folder / "01_two_body_circular_orbit.json"
    data = json.loads(first.read_text(encoding="utf-8"))
    data["config_file"] = str(elsewhere)
    first.write_text(json.dumps(data, indent=2), encoding="utf-8")
    history.append(first, [{"format": 1, "time_utc": "2026-12-07T00:00:00Z", "author": "a", "source": "app",
                            "kind": "created", "path": "", "old": None, "new": "x", "reason": ""}])
    shutil.copytree(TEMPLATES.parent / "meshes", tmp_path / "meshes")  # template 43's ../meshes/ file
    report = project_file.export_project(folder, tmp_path / "p.smsproj", reference_data=REFERENCE)
    return folder, report.path, elsewhere


def test_a_project_round_trips_into_a_new_folder(tmp_path):
    """Every file lands at its place with its SHA-256; each scenario opens;
    the outside configuration is found in external/ by its scenario, whose
    other values are unchanged; the history comes back byte for byte."""
    folder, archive, elsewhere = _project(tmp_path)
    target = tmp_path / "imported"
    report = project_file.import_project(archive, target, reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    manifest = project_file.read_manifest(archive)
    assert sorted(report.scenarios) == sorted(["01_two_body_circular_orbit.json", TEMPLATE_43])
    assert report.files == len(manifest["files"]) and report.notes() == []
    retargeted = {line.split(":")[0] for line in report.retargeted}
    assert retargeted == {"01_two_body_circular_orbit.json", TEMPLATE_43}  # each names a file of external/
    for entry in manifest["files"]:
        if entry["path"] not in retargeted:
            assert hashlib.sha256((target / entry["path"]).read_bytes()).hexdigest() == entry["sha256"]
    assert (target / "01_two_body_circular_orbit.history.jsonl").read_bytes() == \
        history.history_path(folder / "01_two_body_circular_orbit.json").read_bytes()
    from spacemissionstudio.schema.scenario import load_scenario

    scenario = load_scenario(target / "01_two_body_circular_orbit.json")
    assert scenario.config_file.startswith("external/") and (target / scenario.config_file).is_file()
    assert f"01_two_body_circular_orbit.json: config_file -> {scenario.config_file}" in report.retargeted
    original = load_scenario(folder / "01_two_body_circular_orbit.json")
    original.config_file = scenario.config_file
    assert scenario.to_dict() == original.to_dict()
    mesh = [m.path for sc in load_scenario(target / TEMPLATE_43).spacecraft if sc.model for m in sc.model.meshes]
    assert any(path.startswith("external/") and (target / path).is_file() for path in mesh)
    assert not [p for p in target.iterdir() if p.name.startswith(".smsproj-import-")]


def test_a_changed_byte_is_refused_and_nothing_is_written(tmp_path):
    """One byte of one member changed: its SHA-256 no longer matches the
    manifest, the import stops and the target folder stays empty."""
    _folder_path, archive, _ = _project(tmp_path)
    changed = tmp_path / "changed.smsproj"

    def flip(name, data):
        if name == "01_two_body_circular_orbit.history.jsonl":
            data = data[:-2] + bytes([data[-2] ^ 1]) + data[-1:]
        return [(name, data)]

    _rewrite(archive, changed, flip)
    target = tmp_path / "imported"
    with pytest.raises(project_file.ProjectFileError, match="does not match its SHA-256"):
        project_file.import_project(changed, target, reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    assert list(target.iterdir()) == []


@pytest.mark.parametrize("bad", ["../evil.json", "/etc/evil.json", "sub/../../evil.json", "C:/evil.json",
                                 "a\\..\\evil.json"])
def test_a_path_that_leaves_the_folder_is_refused(tmp_path, bad):
    """A member named with ``..``, an absolute path, a drive or ``\\`` is
    refused before anything is written, also when the manifest lists it."""
    _folder_path, archive, _ = _project(tmp_path)
    evil = tmp_path / "evil.smsproj"
    payload = b"{}"

    def add(name, data):
        if name == project_file.MANIFEST:
            manifest = json.loads(data)
            manifest["files"].append({"path": bad, "sha256": hashlib.sha256(payload).hexdigest(),
                                      "size_bytes": len(payload)})
            return [(name, json.dumps(manifest).encode()), (bad, payload)]
        return [(name, data)]

    _rewrite(archive, evil, add)
    target = tmp_path / "imported"
    with pytest.raises(project_file.ProjectFileError, match="refused"):
        project_file.import_project(evil, target, reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    assert list(target.iterdir()) == [] and not (tmp_path / "evil.json").exists()


def test_unlisted_members_newer_projects_and_clashes_are_refused(tmp_path):
    """A member the manifest does not list; a project of a newer schema
    version; a different file already in the target folder."""
    _folder_path, archive, _ = _project(tmp_path)
    extra = tmp_path / "extra.smsproj"
    _rewrite(archive, extra, lambda n, d: [(n, d)] + ([("extra.txt", b"x")] if n == project_file.MANIFEST else []))
    with pytest.raises(project_file.ProjectFileError, match="not in the manifest"):
        project_file.import_project(extra, tmp_path / "a", reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    newer = tmp_path / "newer.smsproj"

    def bump(name, data):
        if name == project_file.MANIFEST:
            manifest = json.loads(data)
            manifest["schema_version"] = project_file.SCHEMA_VERSION + 1
            data = json.dumps(manifest).encode()
        return [(name, data)]

    _rewrite(archive, newer, bump)
    with pytest.raises(project_file.ProjectFileError, match="newer app"):
        project_file.import_project(newer, tmp_path / "b", reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    target = tmp_path / "c"
    target.mkdir()
    (target / TEMPLATE_43).write_text("{}", encoding="utf-8")
    with pytest.raises(project_file.ProjectFileError, match="already there"):
        project_file.import_project(archive, target, reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    assert sorted(p.name for p in target.iterdir()) == [TEMPLATE_43]


def test_a_member_that_expands_too_much_is_refused(tmp_path, monkeypatch):
    """The archive limits: an entry that expands more than MAX_RATIO times,
    and more entries than MAX_MEMBERS."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json")
    report = project_file.export_project(folder, reference_data=REFERENCE)
    bomb = tmp_path / "bomb.smsproj"
    _rewrite(report.path, bomb, lambda n, d: [(n, d)] + ([("zeros.bin", b"\0" * (8 * 1024 ** 2))]
                                                         if n == project_file.MANIFEST else []))
    monkeypatch.setattr(project_file, "MAX_RATIO", 100)
    with pytest.raises(project_file.ProjectFileError, match="expands more than 100 times"):
        project_file.import_project(bomb, tmp_path / "a", reference_data=REFERENCE, loaded_plugins=PLUGINS_HERE)
    monkeypatch.setattr(project_file, "MAX_MEMBERS", 1)
    with pytest.raises(project_file.ProjectFileError, match="more than the 1 read here"):
        project_file.import_project(report.path, tmp_path / "b", reference_data=REFERENCE,
                                    loaded_plugins=PLUGINS_HERE)


def test_the_report_names_plugins_reference_data_old_scenarios_and_scripts(tmp_path):
    """A plugin missing or of another version, reference data that
    differs, a scenario of an older schema version (migrated as Open
    does) and one with a script_block (nothing runs) are each a note."""
    folder = _folder(tmp_path, "01_two_body_circular_orbit.json")
    first = folder / "01_two_body_circular_orbit.json"
    from spacemissionstudio.schema.command import Command
    from spacemissionstudio.schema.scenario import load_scenario, scenario_text

    scenario = load_scenario(first)
    scenario.mission_sequence = [
        Command(kind="propagate", params={"stop_condition": "duration", "duration_days": 0.001}),
        Command(kind="script_block", params={"code": "pass"})]
    first.write_text(scenario_text(scenario), encoding="utf-8")
    report = project_file.export_project(folder, reference_data=REFERENCE)

    def older(name, data):
        if name == project_file.MANIFEST:
            manifest = json.loads(data)
            manifest["plugins"] = [{"name": "drag_x", "distribution": "x", "version": "1.0"},
                                   {"name": "srp_y", "distribution": "y", "version": "2.0"}]
            manifest["scenarios"][0]["schema_version"] = 7
            data = json.dumps(manifest).encode()
        return [(name, data)]

    changed = tmp_path / "older.smsproj"
    _rewrite(report.path, changed, older)
    here = [{"name": "srp_y", "distribution": "y", "version": "2.1"}]
    result = project_file.import_project(changed, tmp_path / "in", reference_data={"sha256": "1" * 64, "files": 3},
                                         loaded_plugins=here)
    assert result.plugins == ["plugin drag_x 1.0 is not installed here", "plugin srp_y is 2.1 here, 2.0 in the project"]
    assert result.reference_data.startswith("the reference data differs")
    assert result.migrated == ["01_two_body_circular_orbit.json: schema version 7"]
    assert result.scripts == ["01_two_body_circular_orbit.json"]
    assert len(result.notes()) == 5
