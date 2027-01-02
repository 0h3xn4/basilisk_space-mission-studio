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
"""Where the file dialogs start (end-to-end test, E2E-21).

Qt starts a file dialog without a folder in the process's current folder.
For the installed Windows app that is the program's own folder: a result
saved there without a look at the folder is hard to find, and an
uninstall may take it along. So every dialog that names no folder starts
in the folder used last: that of the scenario opened or saved, or of the
last file chosen. At first it is the folder the user chose (Settings ›
Start and files › Your files), else the folder the app was started in from
a terminal, else the user's documents.

:func:`install` does it in one place for all dialogs of the app.
"""

from __future__ import annotations

import functools
import os
import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QFileDialog

from . import preferences

_last: Path | None = None


def remember(folder: Path) -> None:
    """The next dialog starts in ``folder``."""
    global _last
    _last = Path(folder).absolute()


def folder() -> Path:
    """Where a dialog starts that names no folder."""
    if _last is not None and _last.is_dir():
        return _last
    return _first_folder()


def home() -> Path:
    """Where a dialog starts that has no scenario's folder to start in: the
    folder the user chose for their files, else the home folder."""
    return preferences.files_folder() or Path.home()


def _first_folder() -> Path:
    chosen = preferences.files_folder()
    if chosen is not None:
        return chosen
    current = Path.cwd()
    interpreter = Path(sys.prefix).resolve()
    own = (interpreter, interpreter.parent)  # the installed app has its Python in a folder of its own
    if current != Path(current.anchor) and os.access(current, os.W_OK) and current.resolve() not in own:
        return current
    documents = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return Path(documents) if documents and Path(documents).is_dir() else Path.home()


def _start(given: str) -> str:
    return given if given and Path(given).is_absolute() else str(folder() / given)


def _starting_in_the_last_folder(ask):
    @functools.wraps(ask)
    def dialog(parent=None, caption="", dir="", *args, **kwargs):  # noqa: A002 -- Qt's own argument names
        answer = ask(parent, caption, _start(str(dir)), *args, **kwargs)
        chosen = answer[0] if isinstance(answer, tuple) else answer
        if isinstance(chosen, (list, tuple)):
            chosen = chosen[0] if chosen else ""
        if chosen:
            path = Path(chosen)
            remember(path if path.is_dir() else path.parent)
        return answer

    return staticmethod(dialog)


def install() -> None:
    """Every file dialog of this process starts as the module says."""
    for name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory"):
        ask = getattr(QFileDialog, name)
        if not hasattr(ask, "__wrapped__"):
            setattr(QFileDialog, name, _starting_in_the_last_folder(ask))
