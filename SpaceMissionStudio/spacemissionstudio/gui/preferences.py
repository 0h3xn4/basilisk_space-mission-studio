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

"""The app's preferences (2027-01): what a user sets once for every
scenario, and the file that carries them to another computer.

A preference belongs to the app, never to a scenario: none of them changes
a scenario file or a number of a run. Each is one key of the app's own
``settings.ini`` with a default and the values it can take
(:data:`PREFERENCES`), so Settings can save all of them to a file, load
them again and put them back to their defaults
(:func:`save_file`, :func:`load_file`, :func:`reset`).

What belongs to one computer (a folder, a compiler, the offline choice,
the name in the change history) is no part of that file. A file can come
from anywhere, so each value is checked as it is read, and one that does
not fit is left out and named.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtGui import QKeySequence

from ..engine import run_store
from ..schema.scenario import CORES_FREE_ENV
from .theme import THEMES, UI_SCALES

FILES_FOLDER = "files/folder"
SAVE_FIRST = "run/save_first"
WHEN_DONE = "run/when_done"
TELL_ME = "run/tell_me"
CORES_FREE = "run/cores_free"
KEEP_RUNS = "runs/keep"
KEEP_GB = "runs/keep_gb"
TIME_AXIS = "plots/time_axis"
PLOT_COLOURS = "export/plot_colours"
PLOT_SIZE = "export/plot_size"

#: What opens when a run ends.
WHEN_DONE_CHOICES = (("results", "Its results"), ("3d", "Its 3D view"), ("stay", "Nothing: stay on the page shown"))
#: How the app says that a run ended while another window is in front.
TELL_ME_CHOICES = (("no", "No"), ("taskbar", "Mark the app in the taskbar"),
                   ("sound", "Mark it and play the system's sound"))
CORES_FREE_CHOICES = ((0, "None: use every core"), (1, "1 core"), (2, "2 cores"), (4, "4 cores"), (8, "8 cores"))
KEEP_RUNS_CHOICES = tuple((count, f"{count} runs") for count in (20, 50, 100, 200))
KEEP_GB_CHOICES = tuple((size, f"{size} GB") for size in (1, 2, 5, 10, 20, 50))  # [GiB]
TIME_AXIS_CHOICES = (("elapsed", "Elapsed time"), ("epoch", "Epoch (UTC)"), ("orbit", "Orbit number"))
PLOT_COLOURS_CHOICES = (("shown", "As on the screen"), ("light", "Always light, for a document"))
#: The size of an exported plot: its name in Settings and the plot's (width, height) [px]; a PNG has twice as many.
PLOT_SIZES = {"standard": ("Standard (PNG: 1400 x 900 px)", (700, 450)),
              "wide": ("Wide (PNG: 2000 x 900 px)", (1000, 450)),
              "large": ("Large (PNG: 2400 x 1500 px)", (1200, 750))}

FILE_FORMAT = "spacemissionstudio-preferences"
FILE_VERSION = 1
_MAX_FILE_BYTES = 1024 * 1024  # [byte] a larger file is no preferences file
_SHORTCUTS = "shortcuts"


class PreferencesError(Exception):
    """A preferences file that cannot be read, with the reason."""


@dataclass(frozen=True)
class Preference:
    """One key of ``settings.ini``: its name in a message, its default and
    the values it can take (none: any text). ``moves`` False: it belongs to
    this computer and stays out of a preferences file."""

    key: str
    name: str
    default: object
    values: tuple = ()
    moves: bool = True

    def read(self, value):
        """``value`` as this preference holds it, or None when it does not
        fit. The ini file gives every value back as text."""
        if isinstance(self.default, bool):
            return {"true": True, "false": False}.get(str(value).lower())
        if not self.values:
            return value if isinstance(value, str) else None
        return next((known for known in self.values if str(known) == str(value) and not isinstance(value, bool)), None)


def _of(choices) -> tuple:
    return tuple(value for value, _text in choices)


PREFERENCES: dict[str, Preference] = {p.key: p for p in (
    Preference("appearance/theme", "Theme", "system", THEMES),
    Preference("appearance/ui_scale", "UI scale", 100, UI_SCALES),  # [%]
    Preference("appearance/reduce_motion", "Motion", False),
    Preference("home/at_start", "At start", "home", ("home", "last")),
    Preference("home/learn_hidden", "Home", False),
    Preference(FILES_FOLDER, "Folder", "", moves=False),
    Preference(SAVE_FIRST, "Before a run", False),
    Preference(WHEN_DONE, "When a run ends, open", "results", _of(WHEN_DONE_CHOICES)),
    Preference(TELL_ME, "Notify at the end", "no", _of(TELL_ME_CHOICES)),
    Preference(CORES_FREE, "Cores to keep free", 0, _of(CORES_FREE_CHOICES)),
    Preference(KEEP_RUNS, "Saved runs", run_store.MAX_SAVED_RUNS, _of(KEEP_RUNS_CHOICES)),
    Preference(KEEP_GB, "Space of the saved runs", run_store.MAX_STORE_BYTES // 1024 ** 3, _of(KEEP_GB_CHOICES)),  # [GiB]
    Preference("appearance/plot_units", "Plot units", "display", ("display", "recorded")),
    Preference(TIME_AXIS, "Time axis", "elapsed", _of(TIME_AXIS_CHOICES)),
    Preference(PLOT_COLOURS, "Exported colours", "shown", _of(PLOT_COLOURS_CHOICES)),
    Preference(PLOT_SIZE, "Exported size", "standard", tuple(PLOT_SIZES)),
    Preference("export/plot_footer", "Exported plots", True),
    Preference("appearance/software_plots", "Plot drawing", False, moves=False),
)}


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def value(key: str):
    """The preference ``key``: the user's, else its default."""
    preference = PREFERENCES[key]
    stored = _settings().value(key)
    known = None if stored is None else preference.read(stored)
    return preference.default if known is None else known


def set_value(key: str, chosen) -> None:
    """Keep ``chosen`` for ``key``. Raises ValueError for a value that the
    preference cannot take."""
    known = PREFERENCES[key].read(chosen)
    if known is None:
        raise ValueError(f"{chosen!r} is no value of {key}")
    settings = _settings()
    settings.setValue(key, known)
    settings.sync()
    if key == CORES_FREE:
        apply_cores_free()


def apply_cores_free() -> None:
    """Tell the batches, which run in processes of their own, how many
    cores stay free (``schema.scenario.usable_thread_count``). They take the
    environment of this process as they start."""
    os.environ[CORES_FREE_ENV] = str(value(CORES_FREE))


def files_folder() -> Path | None:
    """The folder the user chose for their files, or None: none chosen, or
    it is not there (a drive that is not connected)."""
    chosen = str(value(FILES_FOLDER))
    return Path(chosen) if chosen and Path(chosen).is_dir() else None


def plot_size() -> tuple[int, int]:
    """(width, height) [px] of an exported plot without its footer; a PNG has twice as many pixels."""
    return PLOT_SIZES[value(PLOT_SIZE)][1]


# -- the user's own shortcuts ---------------------------------------------------------------------

def shortcuts() -> dict[str, str]:
    """The user's own shortcut of each command that has one: command id ->
    the keys as Qt writes them in a file ("Ctrl+Shift+F9")."""
    settings = _settings()
    settings.beginGroup(_SHORTCUTS)
    own = {key: str(settings.value(key)) for key in settings.childKeys()}
    return {key: keys for key, keys in own.items() if _keys(keys)}


def set_shortcut(command_id: str, keys: str) -> None:
    """Keep ``keys`` as the user's own shortcut of ``command_id``; "" for none."""
    settings = _settings()
    if keys:
        settings.setValue(f"{_SHORTCUTS}/{command_id}", keys)
    else:
        settings.remove(f"{_SHORTCUTS}/{command_id}")
    settings.sync()


def _keys(text) -> str:
    """One key combination as Qt writes it, or "" when ``text`` is none."""
    if not isinstance(text, str) or len(text) > 100:
        return ""
    sequence = QKeySequence(text, QKeySequence.SequenceFormat.PortableText)
    written = sequence.toString(QKeySequence.SequenceFormat.PortableText)
    return written if sequence.count() == 1 and sequence[0].key() != 0 else ""


# -- the preferences file and the defaults --------------------------------------------------------

def reset() -> None:
    """Every preference back to its default, and no shortcut of the user's own."""
    settings = _settings()
    for key in PREFERENCES:
        settings.remove(key)
    settings.remove(_SHORTCUTS)
    settings.sync()
    apply_cores_free()


def save_file(path: Path) -> None:
    """Write the preferences that differ from their defaults, and the
    user's own shortcuts, to ``path`` (JSON)."""
    from .. import __version__

    chosen = {key: value(key) for key, preference in PREFERENCES.items()
              if preference.moves and _settings().contains(key)}
    record = {"format": FILE_FORMAT, "version": FILE_VERSION, "written_by": f"SpaceMissionStudio {__version__}",
              "preferences": chosen, "shortcuts": shortcuts()}
    Path(path).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def read_file(path: Path) -> tuple[dict, dict[str, str], list[str]]:
    """(preferences, shortcuts, left out) of the file at ``path``: what
    fits, and the name of each entry that does not. Raises
    :class:`PreferencesError` when it is no preferences file."""
    try:
        if Path(path).stat().st_size > _MAX_FILE_BYTES:
            raise PreferencesError(f"{Path(path).name} is too large for a preferences file")
        record = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise PreferencesError(f"{Path(path).name} cannot be read: {exc}") from exc
    if not isinstance(record, dict) or record.get("format") != FILE_FORMAT:
        raise PreferencesError(f"{Path(path).name} is not a preferences file of SpaceMissionStudio")
    if record.get("version") != FILE_VERSION:
        raise PreferencesError(f"{Path(path).name} is from a newer version of SpaceMissionStudio")
    entries, own = record.get("preferences", {}), record.get("shortcuts", {})
    if not isinstance(entries, dict) or not isinstance(own, dict):
        raise PreferencesError(f"{Path(path).name} is damaged: its preferences are not a list of names and values")
    chosen, left_out = {}, []
    for key, given in entries.items():
        preference = PREFERENCES.get(key)
        known = preference.read(given) if preference is not None and preference.moves else None
        if known is None:
            left_out.append(key)
        else:
            chosen[key] = known
    keys = {command_id: _keys(text) for command_id, text in own.items()}
    left_out += [command_id for command_id, text in keys.items() if not text]
    return chosen, {command_id: text for command_id, text in keys.items() if text}, left_out


def load_file(path: Path) -> list[str]:
    """Take the preferences of the file at ``path`` in place of this
    computer's; what the file does not name goes back to its default, and
    what belongs to this computer stays. Returns the names left out."""
    chosen, own, left_out = read_file(path)
    here = {key: value(key) for key, preference in PREFERENCES.items()
            if not preference.moves and _settings().contains(key)}
    reset()
    settings = _settings()
    for key, known in {**here, **chosen}.items():
        settings.setValue(key, known)
    for command_id, keys in own.items():
        settings.setValue(f"{_SHORTCUTS}/{command_id}", keys)
    settings.sync()
    apply_cores_free()
    return left_out
