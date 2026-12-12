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
"""The settings of exported plot images (audit 2026-12 HF-11): whether an
image gets a visible footer that names its run (on by default; Settings ›
Appearance turns it off). Kept in the app's settings file, never in an
export."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings

PLOT_FOOTER_KEY = "export/plot_footer"


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def plot_footer() -> bool:
    """An exported plot image shows its provenance footer (default: yes)."""
    value = _settings().value(PLOT_FOOTER_KEY, True)
    return value if isinstance(value, bool) else str(value).lower() not in ("false", "0", "no")


def set_plot_footer(on: bool) -> None:
    settings = _settings()
    settings.setValue(PLOT_FOOTER_KEY, bool(on))
    settings.sync()
