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
"""Project files (``name.smsproj``): the scenarios of one folder, with every
file they need, in one ZIP archive (backlog PROJ-01; decisions PROJ-1 to
PROJ-6).

An archive holds:

- each scenario of the folder (each ``*.json`` file there that opens as a
  scenario), at its name, as it is on disk;
- each scenario's change history (``name.history.jsonl``), when it has one;
- every file a scenario names (:func:`scenario_files.references`: model
  meshes, the project configuration, space-weather and MSFC files). A file
  named relative to the scenario's folder goes to its place, by the copy
  rules of Save As (:func:`scenario_files.plan_copy`: a built-in
  template's own file goes under the folder, and the scenario saved in the
  archive names that place). Any other file (an absolute path, a file
  read from the working folder, a file outside the folder) goes to
  ``external/<n>/<name>`` and the manifest says which reference it stands
  for. A file that is not found is listed as missing;
- on request only (off by default), the last saved run of each scenario
  (:mod:`engine.run_store`: ``run.json`` and ``series.npz``) under
  ``results/<scenario>/``;
- ``manifest.json`` (:data:`MANIFEST`, schema version
  :data:`SCHEMA_VERSION`): each file's path in the archive, size and
  SHA-256, with its role and reference; the app and scenario schema
  versions; the loaded plugins with their versions; the SHA-256 of the
  installed reference data. The reference data itself (SPICE kernels,
  gravity fields, Earth orientation) is not in the archive: ``de430.bsp``
  alone is 114 MB.

The project configuration files are the settings a project's work needs
(decision PROJ-3): the app's own preferences (theme, author, window) are
the user's and stay out.

Basilisk-free, GUI-free.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from . import history, scenario_files

SUFFIX = ".smsproj"
MANIFEST = "manifest.json"
FORMAT = "spacemissionstudio-project"
SCHEMA_VERSION = 1
EXTERNAL = "external"
RESULTS = "results"


class ProjectFileError(Exception):
    """A folder that cannot be exported: no scenario in it, a file in the
    way, or an archive that cannot be written."""


@dataclass
class ExportReport:
    """What :func:`export_project` wrote and what it left out."""

    path: Path
    scenarios: list[str] = field(default_factory=list)  # the scenario files, by name
    files: int = 0  # every file in the archive, the manifest aside
    missing: list[str] = field(default_factory=list)  # "<scenario>: <reference> (<role>)" not found
    skipped: list[str] = field(default_factory=list)  # "<file>: <why>" not a scenario
    results: list[str] = field(default_factory=list)  # the scenarios whose last run is in the archive


def project_path(folder) -> Path:
    """The default archive for ``folder``: ``<folder>/<folder name>.smsproj``."""
    folder = Path(folder)
    return folder / f"{folder.resolve().name}{SUFFIX}"


def scenario_files_in(folder) -> tuple[list[tuple[Path, object]], list[str]]:
    """``([(path, scenario), ...], skipped)``: the ``*.json`` files of
    ``folder`` (not its subfolders) that open as scenarios, sorted by name,
    and the others with the reason."""
    from .schema.scenario import ScenarioValidationError, load_scenario

    found, skipped = [], []
    for path in sorted(Path(folder).glob("*.json")):
        if not path.is_file():
            continue
        try:
            found.append((path, load_scenario(path)))
        except ScenarioValidationError as exc:
            skipped.append(f"{path.name}: {str(exc).splitlines()[0]}")
    return found, skipped


def reference_data_digest() -> dict:
    """The SHA-256 of the installed reference data: of the sorted lines
    ``kind<TAB>name<TAB>sha256`` of each file the Reference data inventory
    lists with a SHA-256 (:func:`engine.reference_data.inventory`), with
    the number of files. Local reads only; a large file's hash is reused
    while it is unchanged (``dependencies.file_record``)."""
    from .engine import reference_data

    lines = sorted(f"{f.kind}\t{f.name}\t{f.sha256}" for f in reference_data.inventory() if f.sha256)
    digest = hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()
    return {"sha256": digest, "files": len(lines)}


def _plugins() -> list[dict]:
    from . import plugins

    return [{"name": p["name"], "distribution": p["distribution"], "version": p["version"]}
            for p in plugins.records()]


def _last_run(runs_root, scenario_name: str):
    """The newest finished (not cancelled) saved run of ``scenario_name``,
    or None."""
    from .engine import run_store

    runs = [run for run in run_store.load_index(runs_root)
            if run.scenario_name == scenario_name and not run.cancelled]
    return max(runs, key=lambda run: run.finished) if runs else None


class _Archive:
    """The staging folder of an export: each file at its archive path,
    with its manifest entry."""

    def __init__(self, root: Path):
        self.root = root
        self.entries: dict[str, dict] = {}
        self._external = 0

    def add(self, source: Path, name: str, **record) -> str:
        """Copy ``source`` to ``name`` (a POSIX path in the archive) unless a
        file of the same SHA-256 is there; :class:`ProjectFileError` when a
        different file is."""
        target = self.root / name
        if target.exists():
            if scenario_files.sha256(target) != scenario_files.sha256(source):
                raise ProjectFileError(f"{name}: two different files would go to this place in the archive; "
                                       "nothing was written")
            return name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        self.entries[name] = {"path": name, **record}
        return name

    def add_external(self, source: Path, **record) -> str:
        """A file from outside the folder: ``external/<n>/<name>``, once
        per file (the same SHA-256 under the same name is stored once)."""
        digest = scenario_files.sha256(source)
        for name, entry in self.entries.items():
            if name.startswith(f"{EXTERNAL}/") and PurePosixPath(name).name == source.name \
                    and scenario_files.sha256(self.root / name) == digest:
                entry.setdefault("also", []).append(record)
                return name
        self._external += 1
        return self.add(source, f"{EXTERNAL}/{self._external}/{source.name}", **record)

    def finish(self) -> list[dict]:
        """The manifest's file entries, sorted by path, each with its size
        and SHA-256."""
        out = []
        for name in sorted(self.entries):
            path = self.root / name
            out.append({**self.entries[name], "size_bytes": path.stat().st_size,
                        "sha256": scenario_files.sha256(path)})
        return out


def _add_scenario(archive: _Archive, folder: Path, path: Path, scenario, report: ExportReport) -> dict:
    """Stage one scenario, its history and the files it names; return its
    manifest record."""
    from .schema.scenario import scenario_text

    name = path.name
    plan = scenario_files.plan_copy(scenario, folder, archive.root)
    in_plan = {item.role for item in plan.files}
    for item in plan.files:
        if item.state == scenario_files.MISSING:
            report.missing.append(f"{name}: {item.reference} ({item.role})")
            continue
        if item.state == scenario_files.OUTSIDE:
            archive.add_external(item.source.resolve(), role=item.role, scenario=name, reference=item.reference)
            continue
        relative = item.target.relative_to(archive.root).as_posix()
        archive.add(item.source, relative, role=item.role, scenario=name, reference=item.saved_reference)
    for role, _owner, _attribute, given, from_scenario in scenario_files.references(scenario):
        if role in in_plan:
            continue
        source = scenario_files.resolve(given, folder if from_scenario else None)
        if not source.is_file():
            report.missing.append(f"{name}: {given} ({role})")
            continue
        archive.add_external(source.resolve(), role=role, scenario=name, reference=given)
    if plan.moved:  # a template's own file under its new place: the archived scenario names it
        scenario_files.retarget(scenario, plan)
        staged = archive.root / name
        staged.write_text(scenario_text(scenario), encoding="utf-8")
        archive.entries[name] = {"path": name, "role": "scenario", "scenario": name, "rewritten": True}
    else:
        archive.add(path, name, role="scenario", scenario=name)
    sidecar = history.history_path(path)
    record = {"file": name, "name": scenario.name,
              "schema_version": json.loads(path.read_text(encoding="utf-8")).get("schema_version")}
    if sidecar.is_file():
        record["history"] = archive.add(sidecar, sidecar.name, role="history", scenario=name)
    return record


def _add_results(archive: _Archive, runs_root, name: str, scenario, report: ExportReport) -> dict | None:
    from .engine import run_store

    run = _last_run(runs_root, scenario.name)
    if run is None:
        return None
    stem = PurePosixPath(name).stem
    source = Path(runs_root) / run.run_id
    files = []
    for child in sorted(source.iterdir()):
        if child.is_file():
            files.append(archive.add(child, f"{RESULTS}/{stem}/{child.name}", role="result", scenario=name,
                                     run=run.run_id))
    report.results.append(name)
    return {"run": run.run_id, "number": run.number, "finished": run.finished.isoformat(timespec="seconds"),
            "files": files, "format_version": run_store.FORMAT_VERSION}


def export_project(folder, out_path=None, *, include_results: bool = False, runs_root=None,
                   reference_data: dict | None = None, progress=None) -> ExportReport:
    """Write the scenarios of ``folder`` and every file they need to the
    project file ``out_path`` (default :func:`project_path`); with
    ``include_results``, the last saved run of each scenario from
    ``runs_root`` (default the app's run store). ``reference_data`` is
    the record :func:`reference_data_digest` gives (computed when None).
    ``progress(done, total)`` is called after each scenario. The archive is
    written to a temporary name and renamed into place, so a failed export
    leaves no half file. Raises :class:`ProjectFileError`."""
    from . import __version__
    from .schema.scenario import CURRENT_SCHEMA_VERSION

    folder = Path(folder)
    if not folder.is_dir():
        raise ProjectFileError(f"{folder}: not a folder")
    out_path = Path(out_path) if out_path is not None else project_path(folder)
    if out_path.suffix != SUFFIX:
        raise ProjectFileError(f"{out_path}: a project file ends in {SUFFIX}")
    found, skipped = scenario_files_in(folder)
    if not found:
        raise ProjectFileError(f"{folder}: no scenario file in this folder")
    report = ExportReport(out_path, skipped=skipped)
    if include_results and runs_root is None:
        from .engine import run_store

        runs_root = run_store.default_root()
    with tempfile.TemporaryDirectory(prefix="smsproj-") as staging:
        archive = _Archive(Path(staging))
        scenarios = []
        for index, (path, scenario) in enumerate(found):
            record = _add_scenario(archive, folder, path, scenario, report)
            if include_results:
                results = _add_results(archive, runs_root, path.name, scenario, report)
                if results is not None:
                    record["results"] = results
            scenarios.append(record)
            report.scenarios.append(path.name)
            if progress is not None:
                progress(index + 1, len(found))
        files = archive.finish()
        manifest = {
            "format": FORMAT,
            "schema_version": SCHEMA_VERSION,
            "app_version": __version__,
            "scenario_schema_version": CURRENT_SCHEMA_VERSION,
            "created_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "folder": folder.resolve().name,
            "scenarios": scenarios,
            "files": files,
            "missing": report.missing,
            "results_included": include_results,
            "plugins": _plugins(),
            "reference_data": reference_data if reference_data is not None else reference_data_digest(),
        }
        report.files = len(files)
        partial = out_path.with_name(f".{out_path.name}.partial")
        try:
            with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                zf.writestr(MANIFEST, json.dumps(manifest, indent=2) + "\n")
                for entry in files:
                    zf.write(archive.root / entry["path"], entry["path"])
            partial.replace(out_path)
        except OSError as exc:
            partial.unlink(missing_ok=True)
            raise ProjectFileError(f"{out_path}: could not write the project file ({exc})") from exc
    return report


def read_manifest(path) -> dict:
    """The manifest of the project file ``path``. Raises
    :class:`ProjectFileError` when it is not a project file."""
    try:
        with zipfile.ZipFile(path) as zf:
            manifest = json.loads(zf.read(MANIFEST).decode("utf-8"))
    except (OSError, KeyError, zipfile.BadZipFile, ValueError) as exc:
        raise ProjectFileError(f"{path}: not a project file ({exc})") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise ProjectFileError(f"{path}: not a project file (no {FORMAT} manifest)")
    return manifest
