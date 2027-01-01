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

"""Autosave / crash-recovery for in-progress scenario edits.

Design-philosophy roadmap item M4 (``docs/ux_roadmap.md``), closing the
one real gap ``docs/ux_audit.md``'s Principle 13 finding flagged: a
crash mid-edit lost unsaved work entirely -- only a CLEAN close
(``gui.main_window.MainWindow.closeEvent``'s own
``_confirm_discard_unsaved`` prompt) ever asked about unsaved changes;
anything that took the process down before that point (a Basilisk
crash, a segfault, a killed process) left nothing behind.

This module needs no ``QApplication`` (plain functions operating on a
``Scenario``/dict and a filesystem path, plus ``QLockFile``), so it's unit-testable
without one -- the same "pure logic, thin Qt wiring in
``main_window.py``" split this project already uses elsewhere (e.g.
``engine/results.py`` vs ``gui/results_widget.py``). ``main_window.py``
owns the ``QTimer`` that calls :func:`write_recovery_file` on a tick,
and the startup check that calls :func:`read_recovery_file`.

One recovery file for each running copy of the app: a window edits
exactly ONE scenario, but a second copy can run beside it (a file
manager's Open with starts one). With one file for all, a second copy
offered the first one's live edits as "recovered work", and its Open,
Save or Discard removed the only copy of them (end-to-end test, E2E-19).
So the first copy writes ``recovery.json``, the next one
``recovery-2.json``, and so on, each with a lock beside it that the
operating system's process list and start-up number (Qt's ``QLockFile``)
show as left behind after a crash or a power cut. Only files that are
left behind are offered at the next start, and a file waits there until
the user chooses Restore or Discard.

Writing it is best-effort: a failure to write (a full disk, a
permissions problem) must never interrupt the user's actual work or
pop an error dialog on every single timer tick -- it's logged and
skipped, same tolerance this feature exists to provide safety margin
for, not a new way for the app to misbehave.

The module-level ``_AUTOSAVE_DIR``/``_RECOVERY_FILE`` constants are
referenced BY NAME inside every function below (never captured as a
bound default argument) specifically so a test can
``monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "...")``
and redirect every function here to an isolated location -- this
module must never touch a real user's home directory from an
automated test run.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import datetime, UTC
from pathlib import Path

from PySide6.QtCore import QLockFile

from ..schema.scenario import Scenario, ScenarioValidationError

_logger = logging.getLogger(__name__)

_AUTOSAVE_DIR = Path.home() / ".spacemissionstudio" / "autosave"
_RECOVERY_FILE = _AUTOSAVE_DIR / "recovery.json"
_MOST_FILES = 50  # copies of the app and files left behind, together

_own: tuple | None = None  # (_RECOVERY_FILE when it was taken, this process's file, its QLockFile)


def _file(number: int) -> Path:
    return _RECOVERY_FILE if number == 1 else _RECOVERY_FILE.with_name(f"{_RECOVERY_FILE.stem}-{number}.json")


def _lock(file: Path) -> QLockFile | None:
    """The lock of ``file``, or None while another running copy holds it."""
    lock = QLockFile(str(file.with_suffix(".lock")))
    lock.setStaleLockTime(0)  # left behind only when its process has ended, however long that one runs
    return lock if lock.tryLock(0) else None


def _own_file(take: bool) -> Path | None:
    """This process's recovery file. With ``take``, the first number that
    nobody uses and where nothing waits for Restore or Discard."""
    global _own
    if _own is not None and _own[0] == _RECOVERY_FILE:
        return _own[1]
    if not take:
        return None
    for file in map(_file, range(1, _MOST_FILES + 1)):
        if not file.exists() and (lock := _lock(file)) is not None:
            _own = (_RECOVERY_FILE, file, lock)
            return file
    raise OSError(f"no free recovery file in {_AUTOSAVE_DIR}")


@dataclass(frozen=True)
class RecoveryInfo:
    """What :func:`write_recovery_file` saved, as read back by
    :func:`read_recovery_file`. ``scenario`` is already a fully parsed,
    validated :class:`Scenario` (never partially-populated) --
    ``original_path`` is where the user's real save target was (or
    ``None`` for a scenario that had never been saved yet), and
    ``saved_at_utc`` is purely informational, shown in the restore
    prompt so the user can judge whether the recovered state is worth
    keeping.
    """

    scenario: Scenario
    original_path: Path | None
    saved_at_utc: str
    file: Path | None = None  # where it was read, for clear_recovery_file


def write_recovery_file(scenario: Scenario, original_path: Path | None) -> None:
    """Best-effort -- see module docstring. Called on every autosave
    timer tick while the editor is dirty (``gui.main_window.MainWindow``),
    only once the in-memory scenario has already been confirmed valid
    (the caller runs it through ``ScenarioEditorWidget.to_scenario()``
    first, same validation a real Save does) -- an incomplete edit
    mid-keystroke is never written here, so a recovery file is always
    restorable the exact same way a normal saved scenario file is.
    """
    envelope = {
        "original_path": str(original_path) if original_path is not None else None,
        "saved_at_utc": datetime.now(UTC).isoformat(),
        "scenario": scenario.to_dict(),
    }
    try:
        _AUTOSAVE_DIR.mkdir(parents=True, exist_ok=True)
        file = _own_file(take=True)
        part = file.with_suffix(".part")  # a crash while writing leaves the last copy whole
        part.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
        part.replace(file)
    except OSError:
        _logger.warning("Could not write an autosave recovery file in %s", _AUTOSAVE_DIR, exc_info=True)


def clear_recovery_file(file: Path | None = None) -> None:
    """Called once a clean state is legitimately reached -- a real
    Save, New, Open, or an explicit "discard unsaved changes" --
    everywhere ``gui.main_window.MainWindow`` already marks the editor
    clean. The whole point of a RECOVERY file is to only exist while
    there's something to recover; leaving a stale one around would
    prompt to restore changes the user already saved or explicitly
    discarded -- exactly the "worse than not having the feature" risk
    the roadmap item itself calls out.

    Without ``file`` it is this process's own. A file left behind by a
    crash goes only when the user restored or discarded it
    (``RecoveryInfo.file``).
    """
    file = file or _own_file(take=False)
    if file is None:
        return
    try:
        file.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        _logger.warning("Could not remove autosave recovery file %s", file, exc_info=True)


def _left_behind() -> list[Path]:
    """The recovery files that no other running copy of the app writes, the newest first."""
    own = _own_file(take=False)
    found = []
    for file in map(_file, range(1, _MOST_FILES + 1)):
        try:
            changed = file.stat().st_mtime
        except OSError:
            continue
        if file != own:
            lock = _lock(file)
            if lock is None:
                continue
            lock.unlock()
        found.append((changed, file))
    return [file for _changed, file in sorted(found, reverse=True)]


def read_recovery_file() -> RecoveryInfo | None:
    """Returns the newest recovery info left behind, or ``None`` if there
    isn't one. Missing, unreadable, or corrupt (a partially-written file from
    a crash mid-write, or a hand-edited one) are all treated the same
    way: nothing to offer -- this feature must never itself crash (or
    block startup) on top of the very crash it exists to help recover
    from. Does NOT delete the file on success -- the caller
    (``gui.main_window.MainWindow``) decides whether the user actually
    restored it before calling :func:`clear_recovery_file`, so
    declining the offer doesn't throw the recovery copy away
    immediately (e.g. in case the window is closed without otherwise
    touching the scenario).
    """
    return next((info for info in map(_read, _left_behind()) if info is not None), None)


def _read(file: Path) -> RecoveryInfo | None:
    try:
        text = file.read_text(encoding="utf-8")
    except UnicodeDecodeError:  # not text: raised at start-up before (audit L13)
        _logger.warning("Autosave recovery file %s is not UTF-8 text -- ignoring", file)
        return None
    except OSError:
        return None
    try:
        envelope = json.loads(text)
    except (ValueError, RecursionError):  # not JSON, or JSON too deep or a number too long to read (audit R5)
        _logger.warning("Autosave recovery file %s is corrupt -- ignoring", file)
        return None
    if not isinstance(envelope, dict):
        _logger.warning("Autosave recovery file %s is malformed -- ignoring", file)
        return None
    try:
        from ..schema import migrations  # local import: avoids a cycle at module load time, same as schema.scenario.load_scenario

        scenario_dict = migrations.migrate(envelope["scenario"])
        scenario = Scenario.from_dict(scenario_dict)
        scenario.validate()
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError, RecursionError, ScenarioValidationError):
        # Whatever load_scenario turns into a refusal: a malformed copy is ignored, never raised at every start (R5).
        _logger.warning("Autosave recovery file %s is malformed -- ignoring", file, exc_info=True)
        return None
    original_path_str = envelope.get("original_path")
    return RecoveryInfo(
        scenario=scenario,
        original_path=Path(original_path_str) if original_path_str else None,
        saved_at_utc=envelope.get("saved_at_utc", "an unknown time"),
        file=file,
    )
