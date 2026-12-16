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
"""The recent scenarios Home lists (UI overhaul plan §7, M3): the last
:data:`MAX_RECENT` scenario files opened or saved, newest first.

Kept with :class:`QSettings` in the app's own ``settings.ini`` (where the
theme choice is kept), not in any scenario or project file.

A recent scenario can be pinned (home screen review 2026-12, rule 1): the
pinned ones come first, in the order they were pinned, and never drop off
the list. :data:`MAX_RECENT` counts the others. Clear empties the others
only; Delete (:func:`forget`) takes off a pinned one too.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

MAX_RECENT = 10  # the plan's "last 10"
_KEY = "recent/scenarios"
_PINNED_KEY = "recent/pinned"
_LAST_KEY = "recent/last"  # the file opened or saved last, pinned or not: what Continue opens


def _settings():
    from PySide6.QtCore import QSettings

    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def _key(path: Path) -> str:
    """How two paths are compared: resolved, and case-blind on Windows."""
    resolved = str(Path(path).expanduser().resolve())
    return resolved.casefold() if Path("A") == Path("a") else resolved


def _read(key: str) -> list[Path]:
    value = _settings().value(key, [])
    if isinstance(value, str):  # an INI list of one reads back as a string
        value = [value]
    return [Path(text) for text in (value or []) if text]


def pinned() -> list[Path]:
    """The pinned scenario files, in the order they were pinned."""
    return _read(_PINNED_KEY)


def is_pinned(path: Path) -> bool:
    return any(_key(other) == _key(path) for other in pinned())


def unpinned() -> list[Path]:
    keys = {_key(path) for path in pinned()}
    return [path for path in _read(_KEY) if _key(path) not in keys][:MAX_RECENT]


def recent() -> list[Path]:
    """The recent scenario files: the pinned ones first, then the others
    newest first (a missing one included)."""
    return pinned() + unpinned()


def _store(paths: list[Path], pins: list[Path] | None = None) -> list[Path]:
    """Keep ``paths`` (the others, newest first) and, when given, ``pins``."""
    settings = _settings()
    if pins is not None:
        settings.setValue(_PINNED_KEY, [str(path) for path in pins])
    pin_keys = {_key(path) for path in (pins if pins is not None else pinned())}
    others = [path for path in paths if _key(path) not in pin_keys][:MAX_RECENT]
    settings.setValue(_KEY, [str(path) for path in others])
    settings.sync()
    return recent()


def remember(path: Path) -> list[Path]:
    """Put ``path`` first; the oldest past :data:`MAX_RECENT` drops off.
    A pinned file keeps its place."""
    path = Path(path).expanduser().resolve()
    settings = _settings()
    settings.setValue(_LAST_KEY, str(path))
    settings.sync()
    return _store([path] + [other for other in unpinned() if _key(other) != _key(path)])


def last() -> Path | None:
    """The scenario file to continue with: the one opened or saved last
    while it is on the list and still there, else the newest one on the
    list that is there (the others first, then the pinned ones). None
    when no listed file is there."""
    listed = recent()
    keys = {_key(path) for path in listed}
    stored = _settings().value(_LAST_KEY, "")
    candidates = ([Path(stored)] if stored and _key(Path(stored)) in keys else []) + unpinned() + pinned()
    return next((path for path in candidates if path.is_file()), None)


def set_pinned(path: Path, pin: bool) -> list[Path]:
    """Pin ``path`` (last of the pinned ones) or unpin it (first of the others)."""
    path = Path(path).expanduser().resolve()
    pins = [other for other in pinned() if _key(other) != _key(path)]
    others = [other for other in unpinned() if _key(other) != _key(path)]
    if pin:
        return _store(others, pins + [path])
    return _store([path] + others, pins)


def forget(path: Path) -> list[Path]:
    """Take ``path`` off the list, pinned or not."""
    return _store([other for other in unpinned() if _key(other) != _key(path)],
                  [other for other in pinned() if _key(other) != _key(path)])


def clear() -> list[Path]:
    """Empty the list but for the pinned files."""
    return _store([])


def folder_text(path: Path) -> str:
    """The folder of ``path`` as Home shows it: ``~/studies/a`` under the
    home folder, else the full folder (audit UX-17: two ``scenario.json``
    of two studies must not look the same)."""
    folder = Path(path).parent
    try:
        return str(Path("~") / folder.relative_to(Path.home()))
    except ValueError:
        return str(folder)


def saved_text(path: Path) -> str:
    """When ``path`` was last written ("saved 12 Dec 2026 14:03", local
    time), or "" when it cannot be read (a missing file)."""
    try:
        when = datetime.fromtimestamp(Path(path).stat().st_mtime)
    except OSError:
        return ""
    return f"saved {when:%d %b %Y %H:%M}"


def describe(path: Path) -> str:
    """The second line of a recent scenario: its folder and when it was
    last saved (audit UX-17)."""
    saved = saved_text(path)
    return folder_text(path) + (f" · {saved}" if saved else "")
