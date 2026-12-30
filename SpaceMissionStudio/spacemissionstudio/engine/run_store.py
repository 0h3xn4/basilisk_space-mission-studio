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
"""Finished runs kept on disk, so they can be compared after the app has
closed (docs/ux-audit.md U-33, decision 5: "saved to disk").

Each run is one folder under the store's root (by default
``~/.spacemissionstudio/runs``)::

    run-0007-20261014T084230/
        run.json     the scenario as it ran, the epoch, when it finished,
                     whether it was cancelled, the provenance, the
                     warnings, each series' name, columns and units, and
                     the scenario file it ran from ("scenario_path", ""
                     for none; absent in a run saved by 2.25.0 or
                     earlier; audit HF-06), and what the run's ground link
                     did ("ground_link", with the record of its commands)
        series.npz   each series' time and data arrays (numpy, no pickle)
        trace.json   the figures' traces and the series' lineage (engine.trace_export;
                     a run saved by 2.21.0 or earlier has none)
        thermal/     each spacecraft's thermal solve on the run, when one was
                     kept (thermal coherence review S6, decisions KS-01 to
                     KS-07): ``<key>.json`` (what was solved, how it
                     converged) and ``<key>.npz`` (its temperatures and
                     states), :func:`save_thermal` and :func:`load_thermal`.
                     A run without it opens as before.

A run is written to a temporary folder and renamed into place, so a crash
mid-write leaves no half run. :func:`load_index` reads only the
``run.json`` files; :func:`load_result` reads one run's arrays when it is
needed. A folder that does not read back (edited, truncated, from a newer
format) is skipped and named in the log, never loaded in part.

Reading is bounded: ``run.json`` at most :data:`MAX_RUN_JSON_BYTES`, the
arrays through ``numpy.load(allow_pickle=False)`` (no code runs from a
file), and only folder names this module writes are opened or deleted.
:func:`prune` keeps the newest :data:`MAX_SAVED_RUNS` runs and at most
:data:`MAX_STORE_BYTES` in all. A pinned run (``"pinned": true`` in its
``run.json``, :func:`set_pinned`; audit HF-07) is never pruned and does
not count toward the number kept; a version before the key reads the run
as before and does not know the pin.

Basilisk-free: it reads and writes :class:`engine.results.ResultSet` only.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sys
import time
import zipfile
from dataclasses import dataclass, field, fields
from datetime import datetime
from typing import Any
from pathlib import Path

import numpy as np

from . import trace_export
from .findings import RULES, Finding
from .results import ResultsError, ResultSet, RunProvenance, TimeSeries

logger = logging.getLogger(__name__)

FORMAT_VERSION = 1
MAX_SAVED_RUNS = 20  # runs kept on disk; the oldest go first
MAX_STORE_BYTES = 2 * 1024 ** 3  # [byte] all saved runs together
MAX_RUN_JSON_BYTES = 50 * 1024 ** 2  # [byte] a larger run.json is not read
_RUN_JSON, _SERIES_NPZ = "run.json", "series.npz"
_THERMAL = "thermal"
MAX_THERMAL_JSON_BYTES = 50 * 1024 ** 2  # [byte] a larger stored solve is not read
_RUN_ID = re.compile(r"^run-(\d{4,})-(\d{8}T\d{6})$")


class RunStoreError(Exception):
    """A saved run that cannot be written or read back."""


def default_root() -> Path:
    """``~/.spacemissionstudio/runs``."""
    return Path.home() / ".spacemissionstudio" / "runs"


@dataclass
class SavedRun:
    """One saved run's ``run.json`` (everything but the arrays)."""

    run_id: str  # the folder name
    number: int  # "Run 7"
    scenario: dict  # Scenario.to_dict() as it ran
    epoch_utc: str
    finished: datetime
    cancelled: bool = False
    series: list[dict] = field(default_factory=list)  # {"name", "columns", "units"} in order
    provenance: dict | None = None
    warnings: list[str] = field(default_factory=list)
    size_bytes: int = 0  # [byte] the folder on disk
    pinned: bool = False  # never pruned (audit HF-07)
    # The scenario file it ran from, "" for none (a new scenario); None in a
    # run saved before this was kept (2.25.0 and earlier; audit HF-06).
    scenario_path: str | None = None
    ground_link: list = field(default_factory=list)  # what its ground link did, as in run.json
    cfs: dict | None = None  # what its link to cFS did, as in run.json

    @property
    def scenario_name(self) -> str:
        return str(self.scenario.get("name", ""))


def same_file(first, second) -> bool:
    """Two paths of one file: resolved, and case-blind on Windows."""
    try:
        a, b = str(Path(first).expanduser().resolve()), str(Path(second).expanduser().resolve())
    except (OSError, RuntimeError, ValueError):
        return False
    return a.casefold() == b.casefold() if Path("A") == Path("a") else a == b


def belongs_to(run_scenario: dict, run_path: str | None, ids: set, path, file_has_id: bool,
               legacy_name: str | None) -> bool:
    """Whether a run (its scenario as it ran and the file it ran from:
    ``run_path``, "" for none, None when not recorded) is a run of the
    scenario whose IDs are ``ids`` (the file's, and one given to it before
    its first save), whose file is ``path`` (None for none; ``file_has_id``:
    the file holds the ID) and whose name is ``legacy_name`` (audit HF-06):

    1. a run with a scenario ID is the scenario's when the IDs match;
    2. else, or when the file has no ID yet, a run from the same file is;
    3. a run saved by 2.25.0 or earlier (no ID, no file recorded) is the
       scenario's when the names match, as those versions listed it.
    """
    run_id = run_scenario.get("scenario_id", "") if isinstance(run_scenario, dict) else ""
    run_id = run_id if isinstance(run_id, str) else ""
    if run_id and run_id in ids:
        return True
    if run_path and path is not None and (not run_id or not file_has_id) and same_file(run_path, path):
        return True
    if run_path is None and not run_id:  # recorded by 2.25.0 or earlier: by its name, as then
        return legacy_name is not None and str(run_scenario.get("name", "")).strip() == legacy_name
    return False


def _run_id(number: int, finished: datetime) -> str:
    return f"run-{number:04d}-{finished:%Y%m%dT%H%M%S}"


def _folder(root: Path, run_id: str) -> Path:
    """The folder of ``run_id``, refusing any name this module does not
    write (so nothing outside the store is ever read or deleted)."""
    if not _RUN_ID.match(run_id):
        raise RunStoreError(f"not a saved run's name: {run_id!r}")
    return Path(root) / run_id


def _folder_size(folder: Path) -> int:
    return sum(p.stat().st_size for p in folder.iterdir() if p.is_file())  # [byte]


def save(root: str | Path, number: int, scenario: dict, result: ResultSet, epoch_utc: str,
         finished: datetime, cancelled: bool = False, scenario_path: str = "") -> SavedRun:
    """Write ``result`` and what produced it as run ``number``;
    ``scenario_path`` is the file it ran from ("" for none). Raises
    :class:`RunStoreError` (the folder is left out) when it cannot."""
    root = Path(root)
    run_id = _run_id(number, finished)
    final = _folder(root, run_id)
    temporary = root / f".{run_id}.partial"
    names = list(result.series)
    record = {
        "format_version": FORMAT_VERSION,
        "number": int(number),
        "scenario": scenario,
        "epoch_utc": epoch_utc or "",
        "finished": finished.isoformat(timespec="seconds"),
        "cancelled": bool(cancelled),
        "scenario_path": str(scenario_path or ""),
        "series": [{"name": name, "columns": [str(c) for c in result.series[name].columns],
                    "units": result.series[name].units} for name in names],
        "provenance": result.provenance.to_dict() if result.provenance is not None else None,
        "warnings": list(result.warnings),
        # What the run's ground link did (ground_link.report.LinkReport), for each spacecraft; absent without one.
        **({"ground_link": [report.to_dict() for report in result.ground_link]} if result.ground_link else {}),
        # What the run's link to cFS did (cfs.report.CfsReport); absent without one.
        **({"cfs": result.cfs.to_dict()} if result.cfs is not None else {}),
        # Each warning's rule (engine.findings), or null: the text above is
        # what an older version reads.
        "warning_rules": [_rule_record(w) for w in result.warnings],
    }
    arrays: dict[str, np.ndarray] = {}
    for index, name in enumerate(names):
        arrays[f"t{index}"] = np.asarray(result.series[name].time_s, dtype=float)
        arrays[f"d{index}"] = np.asarray(result.series[name].data, dtype=float)
    try:
        if temporary.exists():
            shutil.rmtree(temporary)
        temporary.mkdir(parents=True)
        (temporary / _RUN_JSON).write_text(json.dumps(record), encoding="utf-8")
        with open(temporary / _SERIES_NPZ, "wb") as handle:
            np.savez(handle, **arrays)
        try:  # the traces and the series' lineage (TR-R1a-23); without them the run reads as an older one
            trace_export.write(temporary, result)
        except Exception as exc:  # noqa: BLE001 -- a trace that cannot be written never loses the run
            logger.warning("Run %s is saved without trace.json: %s", number, exc)
        if final.exists():
            if (final / _THERMAL).is_dir():  # a run saved again keeps its stored thermal solves (S6)
                shutil.move(str(final / _THERMAL), str(temporary / _THERMAL))
            shutil.rmtree(final)
        temporary.rename(final)
    except (OSError, TypeError, ValueError) as exc:
        shutil.rmtree(temporary, ignore_errors=True)
        raise RunStoreError(f"could not save run {number} in {root}: {exc}") from exc
    return _saved_run(run_id, record, _folder_size(final))


def _rule_record(warning: str) -> dict | None:
    if not isinstance(warning, Finding):
        return None
    return {"rule_id": warning.rule_id, "actual": warning.actual, "limit": warning.limit}


def _warnings(texts: list, rules) -> list[str]:
    """The saved warnings, each with its rule again; a run saved before
    rules, or with a rule this version does not know, gets the text."""
    rules = rules if isinstance(rules, list) and len(rules) == len(texts) else [None] * len(texts)
    warnings: list[str] = []
    for text, rule in zip(texts, rules):
        if isinstance(rule, dict) and rule.get("rule_id") in RULES:
            actual, limit = rule.get("actual"), rule.get("limit")
            warnings.append(Finding(str(text), str(rule["rule_id"]), None if actual is None else str(actual),
                                    None if limit is None else str(limit)))
        else:
            warnings.append(str(text))
    return warnings


def _saved_run(run_id: str, record: dict, size_bytes: int) -> SavedRun:
    if record.get("format_version") != FORMAT_VERSION:
        raise RunStoreError(f"{run_id}: format {record.get('format_version')!r}, this version reads "
                            f"{FORMAT_VERSION}")
    try:
        series = [{"name": str(s["name"]), "columns": [str(c) for c in s["columns"]], "units": str(s.get("units", ""))}
                  for s in record["series"]]
        scenario = record["scenario"]
        if not isinstance(scenario, dict):
            raise TypeError("the scenario is not an object")
        return SavedRun(run_id, int(record["number"]), scenario, str(record.get("epoch_utc", "")),
                        datetime.fromisoformat(str(record["finished"])), bool(record.get("cancelled", False)),
                        series, record.get("provenance"),
                        _warnings(record.get("warnings", []), record.get("warning_rules")),
                        size_bytes, record.get("pinned") is True,
                        str(record["scenario_path"]) if isinstance(record.get("scenario_path"), str) else None,
                        list(record.get("ground_link") or []), record.get("cfs"))
    except (KeyError, TypeError, ValueError) as exc:
        raise RunStoreError(f"{run_id}: {exc}") from exc


def _read_record(folder: Path) -> SavedRun:
    path = folder / _RUN_JSON
    try:
        if path.stat().st_size > MAX_RUN_JSON_BYTES:
            raise RunStoreError(f"{folder.name}: {_RUN_JSON} is larger than {MAX_RUN_JSON_BYTES} bytes")
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RunStoreError(f"{folder.name}: {exc}") from exc
    if not isinstance(record, dict):
        raise RunStoreError(f"{folder.name}: {_RUN_JSON} is not an object")
    return _saved_run(folder.name, record, _folder_size(folder))


def load_index(root: str | Path) -> list[SavedRun]:
    """Every saved run under ``root``, oldest first; unreadable ones are
    skipped and logged."""
    root = Path(root)
    if not root.is_dir():
        return []
    runs = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not _RUN_ID.match(folder.name):
            continue
        try:
            runs.append(_read_record(folder))
        except RunStoreError as exc:
            logger.warning("Skipped a saved run that does not read back: %s", exc)
    return sorted(runs, key=lambda run: (run.number, run.finished))


def _provenance(record: dict | None) -> RunProvenance | None:
    if not isinstance(record, dict):
        return None
    known = {f.name for f in fields(RunProvenance)}
    try:
        return RunProvenance(**{key: value for key, value in record.items() if key in known})
    except TypeError:
        return None


def load_result(root: str | Path, saved: SavedRun) -> ResultSet:
    """The :class:`ResultSet` of ``saved``, read from its folder."""
    folder = _folder(Path(root), saved.run_id)
    result = ResultSet(saved.scenario_name, provenance=_provenance(saved.provenance), warnings=list(saved.warnings))
    try:
        with np.load(folder / _SERIES_NPZ, allow_pickle=False) as arrays:
            for index, entry in enumerate(saved.series):
                result.add(TimeSeries(entry["name"], arrays[f"t{index}"], tuple(entry["columns"]),
                                      arrays[f"d{index}"], entry["units"]))
    except (OSError, EOFError, KeyError, ValueError, zipfile.BadZipFile, ResultsError) as exc:
        raise RunStoreError(f"{saved.run_id}: {exc}") from exc
    # The series' lineage as the run recorded it. A run saved before trace.json has none: the views
    # make it again from the series' names, else say "not recorded" (TR-R1a-23).
    try:
        result.lineage = trace_export.lineage_of(trace_export.read(folder))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        logger.warning("The traces of %s do not read back: %s", saved.run_id, exc)
    result.ground_link = _link_reports(saved)
    result.cfs = _cfs_report(saved)
    return result


def _link_reports(saved: SavedRun) -> list:
    from ..ground_link.report import LinkReport

    try:
        return [LinkReport.from_dict(report) for report in saved.ground_link]
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        logger.warning("The ground link of %s does not read back: %s", saved.run_id, exc)
        return []


def _cfs_report(saved: SavedRun):
    from ..cfs.report import CfsReport

    if saved.cfs is None:
        return None
    try:
        return CfsReport.from_dict(saved.cfs)
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        logger.warning("The link to cFS of %s does not read back: %s", saved.run_id, exc)
        return None


def set_pinned(root: str | Path, run_id: str, pinned: bool) -> SavedRun:
    """Pin ``run_id`` (never pruned) or unpin it: ``"pinned"`` in its
    ``run.json``, written to a temporary file and renamed over the old one,
    so a crash leaves the old or the new file, never half of one. Raises
    :class:`RunStoreError` when the run cannot be read or written."""
    folder = _folder(Path(root), run_id)
    path = folder / _RUN_JSON
    temporary = folder / f".{_RUN_JSON}.partial"
    try:
        if path.stat().st_size > MAX_RUN_JSON_BYTES:
            raise RunStoreError(f"{run_id}: {_RUN_JSON} is larger than {MAX_RUN_JSON_BYTES} bytes")
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise RunStoreError(f"{run_id}: {_RUN_JSON} is not an object")
        _saved_run(run_id, record, 0)  # only a run this version reads is changed
        if pinned:
            record["pinned"] = True
        else:
            record.pop("pinned", None)  # an unpinned run's file is as an older version writes it
        temporary.write_text(json.dumps(record), encoding="utf-8")
        os.replace(temporary, path)
    except (OSError, ValueError) as exc:
        temporary.unlink(missing_ok=True)
        raise RunStoreError(f"could not {'pin' if pinned else 'unpin'} {run_id}: {exc}") from exc
    return _read_record(folder)


def delete(root: str | Path, run_id: str) -> None:
    """Remove one saved run (nothing else: the name must be a run's)."""
    folder = _folder(Path(root), run_id)
    if folder.is_dir():
        shutil.rmtree(folder)


def prune(root: str | Path, keep: int = MAX_SAVED_RUNS, max_bytes: int = MAX_STORE_BYTES) -> list[str]:
    """Delete the oldest runs that are not pinned until at most ``keep``
    unpinned runs remain and all the runs take at most ``max_bytes``; the
    newest run and every pinned run always stay (audit HF-07). Returns the
    deleted runs' names."""
    runs = load_index(root)
    newest = runs[-1] if runs else None
    candidates = [r for r in runs if not r.pinned and r is not newest]  # oldest first
    unpinned = sum(1 for r in runs if not r.pinned)
    total = sum(r.size_bytes for r in runs)  # [byte]
    deleted = []
    while candidates and (unpinned > keep or total > max_bytes):
        oldest = candidates.pop(0)
        try:
            delete(root, oldest.run_id)
            deleted.append(oldest.run_id)
        except OSError as exc:
            logger.warning("Could not delete the saved run %s: %s", oldest.run_id, exc)
            break
        unpinned -= 1
        total -= oldest.size_bytes
    return deleted


def _thermal_key(spacecraft: str) -> str:
    """A stored solve's file name for ``spacecraft`` (any name, so a hash)."""
    return hashlib.sha256(spacecraft.encode("utf-8")).hexdigest()[:24]


def save_thermal(root: str | Path, run_id: str, spacecraft: str, record: dict, arrays: dict) -> None:
    """Store ``spacecraft``'s thermal solve with run ``run_id`` (S6): the
    JSON ``record`` and the numeric ``arrays``, replacing an earlier one.
    Each file is written beside and renamed into place. Raises
    :class:`RunStoreError` when the run is not there or a file cannot be
    written."""
    if not _RUN_ID.match(run_id):
        raise RunStoreError(f"{run_id!r} is not a run of this store")
    folder = _folder(Path(root), run_id)
    if not (folder / _RUN_JSON).is_file():
        raise RunStoreError(f"{run_id}: no such saved run")
    target = folder / _THERMAL
    key = _thermal_key(spacecraft)
    try:
        target.mkdir(exist_ok=True)
        with open(target / f".{key}.npz.partial", "wb") as handle:
            payload: dict[str, Any] = {name: np.asarray(value) for name, value in arrays.items()}
            np.savez_compressed(handle, **payload)
        (target / f".{key}.json.partial").write_text(json.dumps(dict(record, spacecraft=spacecraft)),
                                                    encoding="utf-8")
        os.replace(target / f".{key}.npz.partial", target / f"{key}.npz")
        os.replace(target / f".{key}.json.partial", target / f"{key}.json")
    except (OSError, TypeError, ValueError) as exc:
        for name in (f".{key}.npz.partial", f".{key}.json.partial"):
            (target / name).unlink(missing_ok=True)
        raise RunStoreError(f"could not store the thermal solve of {spacecraft} with {run_id}: {exc}") from exc


# On Windows another process, such as a virus scanner, can hold a file
# that was just renamed into place for a moment: opening it then fails with
# a permission error (STORE-1).
_SHARING_RETRY = sys.platform == "win32"
_SHARING_TRIES = 10
_SHARING_PAUSE_S = 0.1  # [s] so a held file is given up to about a second


def _read_shared(read):
    """``read()``, tried again for a moment while another process holds the
    file on Windows. A file that stays refused raises as before."""
    for attempt in range(_SHARING_TRIES):
        try:
            return read()
        except PermissionError:
            if not _SHARING_RETRY or attempt == _SHARING_TRIES - 1:
                raise
            time.sleep(_SHARING_PAUSE_S)
    raise AssertionError("unreachable")  # pragma: no cover


def _npz_arrays(path: Path) -> dict:
    """Every array of the ``.npz`` file ``path``, read whole and closed."""
    with np.load(path, allow_pickle=False) as found:
        return {name: found[name] for name in found.files}


def load_thermal(root: str | Path, run_id: str, spacecraft: str) -> tuple[dict, dict] | None:
    """``(record, arrays)`` of ``spacecraft``'s stored thermal solve with
    run ``run_id``, or None when there is none. A stored solve that does
    not read back raises :class:`RunStoreError`; it is never read in part."""
    if not _RUN_ID.match(run_id):
        return None
    folder = _folder(Path(root), run_id) / _THERMAL
    key = _thermal_key(spacecraft)
    path, data = folder / f"{key}.json", folder / f"{key}.npz"
    if not path.is_file() or not data.is_file():
        return None
    try:
        if path.stat().st_size > MAX_THERMAL_JSON_BYTES:
            raise RunStoreError(f"{run_id}: the stored thermal solve of {spacecraft} is too large to read")
        record = json.loads(_read_shared(lambda: path.read_text(encoding="utf-8")))
        arrays = _read_shared(lambda: _npz_arrays(data))
    except (OSError, EOFError, ValueError, zipfile.BadZipFile) as exc:
        raise RunStoreError(f"{run_id}: the stored thermal solve of {spacecraft} does not read: {exc}") from exc
    if not isinstance(record, dict) or record.get("spacecraft") != spacecraft:
        raise RunStoreError(f"{run_id}: the stored thermal solve of {spacecraft} is not that spacecraft's")
    return record, arrays


def thermal_spacecraft(root: str | Path, run_id: str) -> list[str]:
    """The spacecraft with a stored thermal solve in run ``run_id``."""
    if not _RUN_ID.match(run_id):
        return []
    names = []
    for path in sorted((_folder(Path(root), run_id) / _THERMAL).glob("*.json")):
        try:
            if path.stat().st_size <= MAX_THERMAL_JSON_BYTES:
                name = json.loads(path.read_text(encoding="utf-8")).get("spacecraft")
                if isinstance(name, str) and path.stem == _thermal_key(name):
                    names.append(name)
        except (OSError, ValueError, AttributeError):
            continue
    return names
