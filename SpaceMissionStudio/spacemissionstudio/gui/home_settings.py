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

"""The two preferences of Home (home screen review 2026-12, rule 3): what
the app shows at start (Home, or the last scenario opened again) and
whether Home shows its Learn section.

Kept with :class:`QSettings` in the app's own ``settings.ini``, as the
recent scenarios are, not in any scenario or project file.
"""

from __future__ import annotations

from pathlib import Path

START_HOME = "home"  # the app starts on Home (the default)
START_LAST = "last"  # the app opens the last scenario again at start
START_CHOICES = ((START_HOME, "Show Home"), (START_LAST, "Open the last scenario again"))
_START_KEY = "home/at_start"
_LEARN_KEY = "home/learn_hidden"


def _settings():
    from PySide6.QtCore import QSettings

    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def at_start() -> str:
    """:data:`START_HOME` or :data:`START_LAST`."""
    value = str(_settings().value(_START_KEY, START_HOME))
    return value if value in (START_HOME, START_LAST) else START_HOME


def set_at_start(value: str) -> None:
    settings = _settings()
    settings.setValue(_START_KEY, value if value in (START_HOME, START_LAST) else START_HOME)
    settings.sync()


def learn_hidden() -> bool:
    """Whether the user hid Home's Learn section."""
    return str(_settings().value(_LEARN_KEY, "false")).lower() == "true"


def set_learn_hidden(hidden: bool) -> None:
    settings = _settings()
    settings.setValue(_LEARN_KEY, "true" if hidden else "false")
    settings.sync()
