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

"""GUI entry point. Launch with ``python3 -m spacemissionstudio.gui.app``, or
via ``spacemissionstudio gui`` (see ``../cli.py``).
"""

from __future__ import annotations

import gc
import logging
import os
import sys
import threading
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from .. import temp_folders
from ..logging_setup import configure_logging
from . import background_threads, feedback
from .icons import app_icon
from .main_window import MainWindow
from .theme import apply_theme, ui_scale_setting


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


def remove_left_behind_folders() -> None:
    """Remove the temporary folders of earlier sessions that were killed
    or crashed (audit R14), and log how many there were."""
    removed = temp_folders.remove_left_behind()
    if removed:
        logging.getLogger(__name__).info("Removed %d temporary folder(s) left behind by earlier sessions", removed)


# The Windows taskbar identity of the app (AppUserModelID).
WINDOWS_APP_ID = "SpaceMissionStudio.SpaceMissionStudio"


def set_windows_app_id(platform: str = sys.platform) -> bool:
    """On Windows, give the process its own AppUserModelID, so the
    taskbar shows the window under the app's icon rather than grouped
    under ``pythonw.exe`` with Python's icon. Must run before the first
    window. Returns whether it was set; elsewhere, or if the call fails,
    nothing changes."""
    if platform != "win32":
        return False
    try:
        import ctypes

        result = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(WINDOWS_APP_ID)
    except (AttributeError, OSError):
        return False
    return result == 0  # S_OK


def freeze_start_up_objects() -> None:
    """Move what start-up made (modules, Qt wrappers, the window) out of
    the garbage collector's full collections (UI overhaul M6a). They live as
    long as the app, yet each full collection walked all of them: 190-234 ms
    on the GUI thread, wherever it fell (a plot switch, a keystroke).
    Collected first, so no garbage is kept."""
    gc.collect()
    gc.freeze()


def main(argv: list | None = None, scenario: Path | None = None) -> int:
    """Start the app; ``scenario`` is a file to open once the window is up
    (``spacemissionstudio gui my.json``, a file manager's Open with:
    audit 2026-12 X-01). A file that does not open is reported in the
    window, as File > Open does."""
    # First thing, before anything else can fail -- see logging_setup's
    # own module docstring for why (direct user feedback: a crash whose
    # only information anywhere was one bare line in a GUI error dialog).
    configure_logging()
    from .. import network

    network.install_guard()  # no other computer is reached but for a download the user asks for
    # In the background: after a crash there can be hundreds of folders.
    threading.Thread(target=remove_left_behind_folders, name="left-behind-folders", daemon=True).start()
    apply_ui_scale()
    set_windows_app_id()
    app = QApplication(argv if argv is not None else sys.argv)
    feedback.install_uncaught_report()  # an uncaught error is said in the window, not only logged (UX-03)
    # Before any worker starts: a collection in a worker thread destroyed
    # widgets there (SRelD K-44), so garbage is collected on this thread only.
    background_threads.install(app)
    app.setApplicationName("SpaceMissionStudio")
    # Needed for QSettings() (the GUI's remembered preferences) to resolve to a stable
    # per-platform location -- QSettings() with no explicit org/app name
    # falls back to whatever these two are set to.
    app.setOrganizationName("AVSLab")
    # Real user report: the taskbar/dock always shows a generic cog icon,
    # never the app icon below. Root cause confirmed by inspecting how
    # Linux desktop shells actually resolve a running window's icon: most
    # (GNOME Shell, KDE Plasma, and Wayland compositors generally) match
    # the window to an installed .desktop entry by "desktop file name" /
    # app-id, then use THAT entry's Icon= -- they do not look at the QIcon
    # passed to setWindowIcon() below at all. Without this call, Qt never
    # tells the compositor which .desktop entry this process corresponds
    # to, so the match fails and the shell falls back to its generic
    # "unknown application" icon (a gear/cog glyph in Adwaita/Breeze/Yaru
    # -derived themes -- exactly what was reported). Matches the
    # "spacemissionstudio" basename used everywhere else a .desktop entry is
    # referenced (packaging/spacemissionstudio.desktop.in's own filename and
    # Icon= key, packaging/deb's desktop entry, install.sh's icon install
    # path). Still needs a matching spacemissionstudio.desktop to actually be
    # installed (via packaging/install.sh or the .deb) for the lookup to
    # resolve to anything -- a from-source run with no .desktop entry
    # installed anywhere on the system falls back to the generic icon
    # regardless of this call, which this alone can't fix.
    app.setDesktopFileName("spacemissionstudio")
    apply_theme(app)
    icon = app_icon()
    app.setWindowIcon(icon)
    # Home first and the other areas once it is painted (start-up review 2026-12, START-1); with a file to
    # open, the whole window at once, as the file opens in its areas.
    window = MainWindow() if scenario is not None else MainWindow(defer_areas=True)
    window.setWindowIcon(icon)
    window.show()
    if scenario is not None:
        window.open_path(Path(scenario))
        QTimer.singleShot(0, freeze_start_up_objects)  # once the window is up
    else:
        # Settings › Layout › At start (home screen review 2026-12): after the recovery check, queued first.
        window.when_built(window.start_up)
        window.when_built(freeze_start_up_objects)  # once the whole window is up
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
