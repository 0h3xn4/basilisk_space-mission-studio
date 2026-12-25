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

"""Starting the GUI again (Settings > Appearance > Restart now, audit
2026-12 HF-18) and the UI scale it starts with. Here, not in ``app``,
because the settings page uses it and ``app`` opens the window that
opens the page (audit CQ-04)."""

from __future__ import annotations

import logging
import os
import sys

from .theme import ui_scale_setting


# Set with QT_SCALE_FACTOR when the scale came from the setting, not from the
# user's environment: a restarted app (Settings > Restart now) inherits both and
# reads the setting again (audit 2026-12 HF-18).
SCALE_FROM_SETTING_ENV = "SPACEMISSIONSTUDIO_SCALE_FROM_SETTING"


def apply_ui_scale(environ=os.environ) -> None:
    """Settings > Appearance > UI scale (M8) as ``QT_SCALE_FACTOR``, which
    Qt reads once, before the application exists; a scale the user's own
    environment sets wins."""
    if environ.pop(SCALE_FROM_SETTING_ENV, None) is not None:
        environ.pop("QT_SCALE_FACTOR", None)  # set by the app that restarted this one: read the setting again
    percent = ui_scale_setting()  # [%]
    if percent != 100 and "QT_SCALE_FACTOR" not in environ:
        environ["QT_SCALE_FACTOR"] = f"{percent / 100:g}"
        environ[SCALE_FROM_SETTING_ENV] = "1"


def restart_command() -> tuple[str, list[str]]:
    """The program and arguments that start the GUI again (Settings >
    Appearance > Restart now, audit 2026-12 HF-18): this Python, the GUI
    module."""
    return sys.executable, ["-m", "spacemissionstudio.gui.app"]


def start_again() -> bool:
    """Start a new GUI process (the window has closed). True if it started."""
    from PySide6.QtCore import QProcess

    program, arguments = restart_command()
    started, _pid = QProcess.startDetached(program, arguments)
    if not started:
        logging.getLogger(__name__).error("Could not start SpaceMissionStudio again: %s %s", program, arguments)
    return bool(started)
