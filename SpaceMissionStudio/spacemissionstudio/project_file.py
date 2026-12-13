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
  (:mod:`engine.run_store`: ``run.json``, ``series.npz`` and, for a run
  saved after 2.20.0, ``trace.json``) under ``results/<scenario>/``;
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

Reading one back (:func:`import_project`, backlog PROJ-02; decisions
PROJ-7 to PROJ-11) checks the whole archive before anything opens or
lands in the target folder: the archive's size, the number of members,
each member's size and compression ratio, each member's name (no
absolute path, no ``..``, no link, no two names that differ only in
case), and each member's size and SHA-256 against the manifest. Only
then are the files moved into the folder, each scenario is opened as
Open opens it (an older one is migrated in memory), and a file that came
from outside the folder is pointed at by its scenario. The report names
the plugins that are missing or of another version, reference data that
differs, the references that were missing at the export, and the
scenarios with a ``script_block``, which never runs without consent:
the import runs nothing.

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
# The import's limits (decision PROJ-7): far above a real project (the run
# store keeps at most 2 GiB of runs), low enough that a damaged or hostile
# archive cannot fill the disk or the memory.
MAX_ARCHIVE_BYTES = 4 * 1024 ** 3  # [byte] the .smsproj file
MAX_MEMBERS = 20_000  # entries in the archive
MAX_MEMBER_BYTES = 2 * 1024 ** 3  # [byte] one entry, uncompressed
MAX_TOTAL_BYTES = 8 * 1024 ** 3  # [byte] all entries, uncompressed
MAX_RATIO = 1000  # [-] uncompressed over compressed size of one entry larger than 1 MiB
MAX_MANIFEST_BYTES = 50 * 1024 ** 2  # [byte]
_RATIO_FLOOR = 1024 ** 2  # [byte] smaller entries are not checked for their ratio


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


def _last_run(runs_root, scenario, path):
    """The newest finished (not cancelled) saved run of ``scenario``, the
    file at ``path``: by its scenario ID and file, not its name (audit
    HF-06, :func:`engine.run_store.belongs_to`), or None."""
    from .engine import run_store

    ids = {scenario.scenario_id} if scenario.scenario_id else set()
    runs = [run for run in run_store.load_index(runs_root)
            if not run.cancelled and run_store.belongs_to(run.scenario, run.scenario_path, ids, path,
                                                         bool(scenario.scenario_id), scenario.name.strip() or None)]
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


def _add_results(archive: _Archive, runs_root, name: str, scenario, report: ExportReport,
                 path=None) -> dict | None:
    from .engine import run_store

    run = _last_run(runs_root, scenario, path)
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
                results = _add_results(archive, runs_root, path.name, scenario, report, path)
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


@dataclass
class ImportReport:
    """What :func:`import_project` wrote, and what needs a look."""

    folder: Path
    scenarios: list[str] = field(default_factory=list)  # the scenario files written
    files: int = 0  # every file written
    migrated: list[str] = field(default_factory=list)  # "<file>: schema version N" older than this app's
    plugins: list[str] = field(default_factory=list)  # a plugin missing here, or of another version
    reference_data: str = ""  # how this computer's reference data differs, or ""
    missing: list[str] = field(default_factory=list)  # references missing at the export
    scripts: list[str] = field(default_factory=list)  # scenarios with a script_block: they run only with consent
    retargeted: list[str] = field(default_factory=list)  # "<file>: <role> -> <new path>"

    def notes(self) -> list[str]:
        """Each finding as one line, for a report or a NoteList."""
        lines = [f"{line}: opens migrated to this version" for line in self.migrated]
        lines += self.plugins
        lines += [self.reference_data] if self.reference_data else []
        lines += [f"missing at the export: {line}" for line in self.missing]
        lines += [f"{line}: has a script_block, which runs only after you allow it" for line in self.scripts]
        return lines


def _member_name(name: str) -> str | None:
    """``name`` when it is a safe relative POSIX path in the archive, else
    None: no absolute path, drive, ``\\``, ``.`` or ``..`` part, no empty part."""
    if not name or "\\" in name or name.startswith("/") or ":" in name.split("/", 1)[0]:
        return None
    parts = name.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return None
    return name


def _checked_members(zf: zipfile.ZipFile, path) -> dict[str, zipfile.ZipInfo]:
    """The archive's file entries by name, each within the limits; raises
    :class:`ProjectFileError` naming the first entry that is not."""
    infos = zf.infolist()
    if len(infos) > MAX_MEMBERS:
        raise ProjectFileError(f"{path}: {len(infos)} entries, more than the {MAX_MEMBERS} read here")
    members, folded, total = {}, set(), 0
    for info in infos:
        if info.is_dir():
            continue
        name = _member_name(info.filename)
        if name is None:
            raise ProjectFileError(f"{path}: the entry {info.filename!r} is not a plain relative path: refused")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise ProjectFileError(f"{path}: the entry {name} is a link: refused")
        if name.lower() in folded:
            raise ProjectFileError(f"{path}: two entries are named {name} (case aside): refused")
        folded.add(name.lower())
        if info.file_size > MAX_MEMBER_BYTES:
            raise ProjectFileError(f"{path}: {name} is {info.file_size} bytes uncompressed, more than the "
                                   f"{MAX_MEMBER_BYTES} read here")
        if info.file_size > _RATIO_FLOOR and info.file_size > MAX_RATIO * max(info.compress_size, 1):
            raise ProjectFileError(f"{path}: {name} expands more than {MAX_RATIO} times: refused")
        total += info.file_size
        if total > MAX_TOTAL_BYTES:
            raise ProjectFileError(f"{path}: the entries hold more than {MAX_TOTAL_BYTES} bytes uncompressed")
        members[name] = info
    return members


def _manifest_of(zf: zipfile.ZipFile, members: dict, path) -> dict:
    info = members.get(MANIFEST)
    if info is None:
        raise ProjectFileError(f"{path}: not a project file (no {MANIFEST})")
    if info.file_size > MAX_MANIFEST_BYTES:
        raise ProjectFileError(f"{path}: {MANIFEST} is larger than {MAX_MANIFEST_BYTES} bytes")
    try:
        manifest = json.loads(zf.read(info).decode("utf-8"))
    except (ValueError, zipfile.BadZipFile, OSError, RuntimeError) as exc:
        raise ProjectFileError(f"{path}: {MANIFEST} cannot be read ({exc})") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise ProjectFileError(f"{path}: not a project file (no {FORMAT} manifest)")
    version = manifest.get("schema_version")
    if not isinstance(version, int) or version < 1:
        raise ProjectFileError(f"{path}: the manifest has no valid schema version")
    if version > SCHEMA_VERSION:
        raise ProjectFileError(f"{path}: made by a newer app (project schema version {version}; this app reads "
                               f"up to {SCHEMA_VERSION}). Update SpaceMissionStudio to open it")
    files = manifest.get("files")
    if not isinstance(files, list) or not all(isinstance(f, dict) and isinstance(f.get("path"), str) for f in files):
        raise ProjectFileError(f"{path}: the manifest's file list is not valid")
    return manifest


def _extract_checked(zf: zipfile.ZipFile, members: dict, manifest: dict, staging: Path, path) -> list[dict]:
    """Extract every listed file into ``staging`` and check its size and
    SHA-256; :class:`ProjectFileError` when a file differs, is not listed,
    or is listed but absent."""
    listed = {entry["path"]: entry for entry in manifest["files"]}
    if len(listed) != len(manifest["files"]):
        raise ProjectFileError(f"{path}: the manifest lists a file twice")
    unlisted = sorted(set(members) - set(listed) - {MANIFEST})
    if unlisted:
        raise ProjectFileError(f"{path}: {unlisted[0]} is in the archive but not in the manifest: refused")
    for name, entry in listed.items():
        if _member_name(name) is None or name == MANIFEST:
            raise ProjectFileError(f"{path}: the manifest names {name!r}, not a plain relative path: refused")
        info = members.get(name)
        if info is None:
            raise ProjectFileError(f"{path}: {name} is in the manifest but not in the archive")
        target = staging / name
        target.parent.mkdir(parents=True, exist_ok=True)
        digest, size = hashlib.sha256(), 0
        try:
            with zf.open(info) as source, target.open("wb") as out:
                for block in iter(lambda: source.read(1 << 20), b""):
                    size += len(block)
                    if size > MAX_MEMBER_BYTES:
                        raise ProjectFileError(f"{path}: {name} is larger than it says")
                    digest.update(block)
                    out.write(block)
        except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as exc:
            raise ProjectFileError(f"{path}: {name} cannot be read ({exc})") from exc
        if size != entry.get("size_bytes") or digest.hexdigest() != entry.get("sha256"):
            raise ProjectFileError(f"{path}: {name} does not match its SHA-256 in the manifest: the file was "
                                   "changed or damaged; nothing was imported")
    return list(listed.values())


def _retarget_external(staging: Path, folder: Path, entries: list[dict], report: ImportReport) -> None:
    """Point each scenario in ``staging`` at the files that came from
    outside its folder (``external/...``): a mesh or configuration by its
    path relative to the folder, a space-weather or MSFC file (read from
    the working folder) by its absolute path in ``folder``. The scenario is
    read without its configuration (that may be the file retargeted) and
    written again (decision PROJ-9)."""
    from .schema.scenario import parse_scenario_text, scenario_text

    wanted: dict[str, dict[str, str]] = {}
    for entry in entries:
        if not entry["path"].startswith(f"{EXTERNAL}/"):
            continue
        for record in [entry, *entry.get("also", [])]:
            if record.get("scenario") and record.get("role"):
                wanted.setdefault(record["scenario"], {})[record["role"]] = entry["path"]
    for name, roles in sorted(wanted.items()):
        path = staging / name
        scenario = parse_scenario_text(path.read_text(encoding="utf-8"), str(path))
        for role, owner, attribute, _given, from_scenario in list(scenario_files.references(scenario)):
            if role in roles:
                new = roles[role] if from_scenario else str((folder / roles[role]).resolve())
                setattr(owner, attribute, new)
                report.retargeted.append(f"{name}: {role} -> {new}")
        path.write_text(scenario_text(scenario), encoding="utf-8")


def _environment_notes(manifest: dict, report: ImportReport, reference_data: dict | None, loaded: list[dict] | None):
    here = {p["name"]: p.get("version", "") for p in (loaded if loaded is not None else _plugins())}
    for plugin in manifest.get("plugins", []):
        name, version = plugin.get("name", "?"), plugin.get("version", "")
        if name not in here:
            report.plugins.append(f"plugin {name} {version} is not installed here")
        elif here[name] != version:
            report.plugins.append(f"plugin {name} is {here[name]} here, {version} in the project")
    recorded = manifest.get("reference_data") or {}
    local = reference_data if reference_data is not None else reference_data_digest()
    if recorded.get("sha256") and recorded.get("sha256") != local.get("sha256"):
        report.reference_data = (f"the reference data differs from the project's ({local.get('files')} files here, "
                                 f"{recorded.get('files')} at the export): results can differ")


def import_project(path, folder, *, reference_data: dict | None = None,
                   loaded_plugins: list[dict] | None = None) -> ImportReport:
    """Read the project file ``path`` into ``folder`` (made when needed).
    Every check (:func:`_checked_members`, the manifest, each file's
    SHA-256) passes before anything lands in ``folder``; a file of the
    archive that is in ``folder`` already is refused unless it is the same
    file (same SHA-256). ``reference_data`` and ``loaded_plugins`` are
    this computer's (computed when None). Raises :class:`ProjectFileError`;
    nothing is written then."""
    from .schema.scenario import CURRENT_SCHEMA_VERSION, ScenarioValidationError, load_scenario
    from .schema.command import script_blocks

    path, folder = Path(path), Path(folder)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ProjectFileError(f"could not read {path}: {exc.strerror or exc}") from None
    if size > MAX_ARCHIVE_BYTES:
        raise ProjectFileError(f"{path} is {size} bytes, more than the {MAX_ARCHIVE_BYTES} read here")
    if folder.exists() and not folder.is_dir():
        raise ProjectFileError(f"{folder}: not a folder")
    folder.mkdir(parents=True, exist_ok=True)
    report = ImportReport(folder)
    with tempfile.TemporaryDirectory(prefix=".smsproj-import-", dir=folder) as staging_name:
        staging = Path(staging_name)
        try:
            zf = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError) as exc:
            raise ProjectFileError(f"{path}: not a project file (not a ZIP archive: {exc})") from None
        with zf:
            members = _checked_members(zf, path)
            manifest = _manifest_of(zf, members, path)
            entries = _extract_checked(zf, members, manifest, staging, path)
        clashes = [e["path"] for e in entries if (folder / e["path"]).exists()
                   and (not (folder / e["path"]).is_file()
                        or scenario_files.sha256(folder / e["path"]) != e["sha256"])]
        if clashes:
            raise ProjectFileError(f"{folder}: a different {clashes[0]} is already there"
                                   + (f" (and {len(clashes) - 1} more)" if len(clashes) > 1 else "")
                                   + ". Import into an empty folder; nothing was imported")
        listed = {e["path"] for e in entries}
        records = manifest.get("scenarios")
        if not isinstance(records, list) or not records or not all(
                isinstance(r, dict) and r.get("file") in listed for r in records):
            raise ProjectFileError(f"{path}: the manifest's scenario list does not match the archive")
        try:
            _retarget_external(staging, folder, entries, report)
            opened = {r["file"]: load_scenario(staging / r["file"]) for r in records}  # as Open opens them
        except ScenarioValidationError as exc:
            raise ProjectFileError(f"{path}: a scenario does not open ({str(exc).splitlines()[0]}); "
                                   "nothing was imported") from exc
        for entry in entries:
            target = folder / entry["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(staging / entry["path"], target)
    report.files = len(entries)
    for record in records:
        name = record["file"]
        scenario = opened[name]
        report.scenarios.append(name)
        version = record.get("schema_version")
        if isinstance(version, int) and version < CURRENT_SCHEMA_VERSION:
            report.migrated.append(f"{name}: schema version {version}")
        if script_blocks(scenario.mission_sequence):
            report.scripts.append(name)
    report.missing = [str(line) for line in manifest.get("missing", [])]
    _environment_notes(manifest, report, reference_data, loaded_plugins)
    return report
