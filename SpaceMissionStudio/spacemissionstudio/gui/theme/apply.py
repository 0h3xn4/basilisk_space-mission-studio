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
"""Applying the theme: live, at any time, without a restart.

:func:`apply_theme` selects the tokens, sets the application's palette and
its one style sheet, and then emits :data:`signals`'s ``changed``. Widgets
styled by the sheet restyle themselves; what paints colours itself (plots,
diagrams, item colours in lists) connects to ``changed`` and redraws.

The choice (Settings > Appearance: System, Light, Dark or Dim) is kept in
``~/.spacemissionstudio/settings.ini``. With System, the theme follows the
platform's colour scheme, also when it changes while the app runs. Dim
(audit 2026-12 VC-07) is a calm low-light theme for long sessions: the
surfaces off black and body text at about 11:1.
"""

from __future__ import annotations

import gc
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt, QThread, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QWidget
from shiboken6 import isValid

from .style import AppStyle
from . import native_style, state
from .fonts import load_fonts, ui_font
from .qss import stylesheet
from .typography import UI_FONT_FAMILY, WINDOW_MIN_SIZE

THEMES = ("system", "light", "dark", "dim")  # the Settings > Appearance choices


class _Signals(QObject):
    changed = Signal(str)  # "light", "dark" or "dim", after the new theme is in place


signals = _Signals()
last_apply_ms = [0.0]  # [ms] how long the last apply_theme took (measured, for the timing log)
_followed: list = []  # the application whose colour-scheme changes are followed


def _settings():
    from PySide6.QtCore import QSettings

    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def theme_setting() -> str:
    """The theme choice: ``"system"`` (the default), ``"light"``, ``"dark"`` or ``"dim"``."""
    value = str(_settings().value("appearance/theme", "system"))
    return value if value in THEMES else "system"


def set_theme_setting(value: str) -> None:
    """Remember the theme choice."""
    if value not in THEMES:
        raise ValueError(f"theme must be one of {THEMES}, not {value!r}")
    settings = _settings()
    settings.setValue("appearance/theme", value)
    settings.sync()


# [%] the Settings > Appearance choices, applied when the app starts (Restart now applies one at once).
# Up to 200 % for long sessions and reduced vision (audit 2026-12 HF-18).
UI_SCALES = (90, 100, 110, 125, 150, 175, 200)


def ui_scale_setting() -> int:
    """The UI scale chosen [%] (100 by default)."""
    try:
        value = int(_settings().value("appearance/ui_scale", 100))
    except (TypeError, ValueError):
        return 100
    return value if value in UI_SCALES else 100


def largest_fitting_ui_scale(screen: tuple[int, int]) -> int:
    """The largest UI scale [%] at which the main window fits a screen whose
    available area is ``screen`` (width, height) [px] at 100 %: its minimum
    (``WINDOW_MIN_SIZE``) and a title bar fit (audit 2026-12 VC-01). The
    smallest scale when none fits."""
    from .dialogs import TITLE_BAR_ROOM

    width, height = screen  # [px]
    fitting = [percent for percent in UI_SCALES
               if width * 100 / percent >= WINDOW_MIN_SIZE[0]
               and height * 100 / percent - TITLE_BAR_ROOM >= WINDOW_MIN_SIZE[1]]
    return max(fitting, default=UI_SCALES[0])


def set_ui_scale_setting(percent: int) -> None:
    """Remember the UI scale [%], for the next start (``QT_SCALE_FACTOR`` is read before the window exists)."""
    if percent not in UI_SCALES:
        raise ValueError(f"the UI scale must be one of {UI_SCALES} %, not {percent!r}")
    settings = _settings()
    settings.setValue("appearance/ui_scale", percent)
    settings.sync()


def reduce_motion() -> bool:
    """Reduce motion: toasts appear and go without fading, and a busy bar
    that does not know how long it takes stands still (it is hidden; the
    words beside it say what runs). Until the user sets it, it follows the
    system's own setting (:func:`system_reduces_motion`, audit 2026-12
    VC-14)."""
    value = _settings().value("appearance/reduce_motion", None)
    if value is None:
        return system_reduces_motion()
    return str(value).lower() == "true"


_system_motion: list[bool] = []  # the system's setting, read once per process


def system_reduces_motion() -> bool:
    """Whether the system asks for less motion: Windows "Show animations in
    Windows" off, GNOME's ``enable-animations`` off or macOS "Reduce
    motion" on. False where it cannot tell. Read once, then kept."""
    if not _system_motion:
        _system_motion.append(_read_system_motion())
    return _system_motion[0]


def _read_system_motion() -> bool:
    import shutil
    import subprocess
    import sys

    try:
        if sys.platform == "win32":
            import ctypes

            animated = ctypes.c_int(1)
            spi_getclientareaanimation = 0x1042
            if ctypes.windll.user32.SystemParametersInfoW(spi_getclientareaanimation, 0, ctypes.byref(animated), 0):
                return not animated.value
            return False
        if sys.platform == "darwin":
            command = ["defaults", "read", "com.apple.universalaccess", "reduceMotion"]
            on = "1"
        elif shutil.which("gsettings"):
            command = ["gsettings", "get", "org.gnome.desktop.interface", "enable-animations"]
            on = "false"
        else:
            return False
        # A fixed argument list naming the platform's own settings tool, no shell.
        result = subprocess.run(command, capture_output=True, text=True, timeout=2, check=False)  # noqa: S603
        return result.returncode == 0 and result.stdout.strip() == on
    except (OSError, ValueError, subprocess.SubprocessError, AttributeError):
        return False


def set_reduce_motion(on: bool) -> None:
    settings = _settings()
    settings.setValue("appearance/reduce_motion", "true" if on else "false")
    settings.sync()


def resolve_theme(setting: str, app: QApplication | None = None) -> str:
    """``"light"``, ``"dark"`` or ``"dim"`` for the setting: ``"system"``
    follows the platform's colour scheme (light when it does not say)."""
    if setting in ("light", "dark", "dim"):
        return setting
    app = app or QApplication.instance()
    if app is not None and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
        return "dark"
    return "light"


def _palette(app: QApplication) -> QPalette:
    t = state.TOKENS
    palette = QPalette(app.palette())
    roles = {
        QPalette.ColorRole.Window: "bg.canvas", QPalette.ColorRole.WindowText: "text.primary",
        QPalette.ColorRole.Base: "bg.surface", QPalette.ColorRole.AlternateBase: "bg.surface",
        QPalette.ColorRole.Text: "text.primary", QPalette.ColorRole.Button: "bg.surface",
        QPalette.ColorRole.ButtonText: "text.primary", QPalette.ColorRole.Highlight: "accent.soft",
        QPalette.ColorRole.HighlightedText: "text.primary", QPalette.ColorRole.ToolTipBase: "bg.raised",
        QPalette.ColorRole.ToolTipText: "text.primary", QPalette.ColorRole.PlaceholderText: "text.muted",
        QPalette.ColorRole.Link: "text.link", QPalette.ColorRole.Mid: "text.secondary",
        QPalette.ColorRole.Light: "bg.raised", QPalette.ColorRole.Midlight: "border.subtle",
        QPalette.ColorRole.Dark: "border.strong", QPalette.ColorRole.Shadow: "shadow",
    }
    for role, token in roles.items():
        palette.setColor(QPalette.ColorGroup.All, role, QColor(t[token]))
    if hasattr(QPalette.ColorRole, "Accent"):
        palette.setColor(QPalette.ColorGroup.All, QPalette.ColorRole.Accent, QColor(t["accent"]))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(t["text.disabled"]))
    return palette


@contextmanager
def widgets_kept_alive(app: QApplication) -> Iterator[Callable[..., None]]:
    """No widget is deleted while Qt restyles ``app`` in this block (SRelD
    K-44, decision K44-13). The block makes each app-wide change through
    the function it is given: ``restyle(app.setStyleSheet, sheet)``.

    Qt restyles the whole application from a copy of the list of all
    widgets that it makes before it starts (``QApplication::setStyle``,
    under ``setStyleSheet``). A widget deleted while Qt works through
    that copy stays in it, and Qt reads it later: an access violation in
    ``QPalette::operator=`` under ``QStyleSheetStyle::polish`` (Windows CI,
    PR #474, job 153691360173) or a segmentation fault in
    ``QWidget::style()`` (Linux). Python code runs during the restyle (the
    app's style polishes every widget, event filters see the style and
    palette changes), and Python can delete a widget there. So:

    - widgets handed to ``deleteLater`` are deleted first, when no event
      loop runs on this thread (start-up, scripts, tests; Qt WebEngine
      does the same for its own widgets). Inside a running event loop the
      loop deletes them after the current event, and a delete here could
      reach an object whose code is still running;
    - the automatic garbage collection waits until the end of the block:
      it frees a dropped widget at any allocation of Python code. It is
      given back as it was;
    - each change holds a Python reference to every widget there is when
      it starts (the widgets Qt's copy holds), so a widget that Python
      owns, and whose last other reference goes meanwhile, is deleted
      only after that change. A widget made during one change is held by
      the next.
    """
    if QThread.currentThread().loopLevel() == 0:
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    collecting = gc.isenabled()
    gc.disable()

    def restyle(change: Callable[..., None], *args) -> None:
        alive = app.allWidgets()
        try:
            change(*args)
        finally:
            del alive  # a widget that Python dropped meanwhile goes now, after the change

    try:
        yield restyle
    finally:
        if collecting:
            gc.enable()


def style_sheet_in_use(app: QApplication) -> str:
    """The style sheet that ``app`` is drawn with, by the C++ style
    (decision CPP-11) or by Qt; "" without the theme."""
    return native_style.sheet() if native_style.in_place(app) and native_style.sheet() else app.styleSheet()


def set_app_style_sheet(app: QApplication, sheet: str) -> None:
    """Set ``app``'s style sheet to ``sheet``, clearing the old one first,
    with every widget kept alive while Qt restyles
    (:func:`widgets_kept_alive`).

    Never one sheet straight over another (SRelD K-44, audit 2026-12
    CQ-01). Qt then re-polishes every object in its style-rule cache
    (``QStyleSheetStyle::repolish``), and that cache can still hold
    widgets that are already deleted: widgets that a theme switch
    replaced and gave to ``deleteLater``. Qt read a deleted widget and
    the process crashed (a segmentation fault in the test fixtures that
    put the old sheet back, Linux and Windows CI). An empty sheet first
    drops the cache without reading it, and the new sheet polishes only
    the widgets that are alive. It is also about five times faster than
    letting Qt compare every widget's old and new rules (measured on the
    main window).
    """
    with widgets_kept_alive(app) as restyle:
        if native_style.in_place(app):  # Qt draws this sheet, or none: the C++ style is plain Fusion under it
            restyle(native_style.show, "")
        if app.styleSheet():  # also for the same sheet: Qt re-polishes from its cache then too
            restyle(app.setStyleSheet, "")
        restyle(app.setStyleSheet, sheet)


# The AppStyle that apply_theme set last. Qt deletes it when anything sets
# another style, sheet or no sheet.
_app_style: list[AppStyle | None] = [None]


def _app_style_in_place(app: QApplication) -> bool:
    """Whether ``app``'s style is an :class:`AppStyle`. While a style sheet
    is set, ``app.style()`` is Qt's style-sheet style around the real one,
    so the one apply_theme set counts while Qt has not deleted it. A sheet
    alone did not count before: a style set under a sheet (as tests reset
    "Fusion") then stayed, and no dialog was fitted to the screen."""
    if isinstance(app.style(), AppStyle):
        return True
    mine = _app_style[0]
    return bool(app.styleSheet()) and mine is not None and isValid(mine)


def apply_theme(app: QApplication, theme: str | None = None) -> str:
    """Apply ``theme`` (``"light"``, ``"dark"`` or ``"dim"``; None: the theme
    setting) to ``app``, live. Returns the theme applied.

    "Fusion" is the base style (:class:`theme.style.AppStyle` on top): the one built-in Qt style that renders the
    same on Linux and Windows and that style sheets restyle
    predictably. The sheet is cleared before the new one is set
    (:func:`set_app_style_sheet`), and no widget is deleted while Qt
    restyles (:func:`widgets_kept_alive`).
    """
    started = time.perf_counter()
    mode = theme or resolve_theme(theme_setting(), app)
    state.select(mode)
    # Once a sheet is set, app.style() is Qt's style-sheet style, whose
    # name() is empty: checked then, every switch set Fusion again, a second
    # restyle of every widget. The sheet only ever goes on top of Fusion.
    sheet = stylesheet(state.TOKENS, state.SERIES_COLORS)
    native = native_style.library() is not None  # the same sheet, drawn by the C++ style (decision CPP-11)
    with widgets_kept_alive(app) as restyle:  # style, font and palette reach every widget too
        if native and not native_style.in_place(app):
            if app.styleSheet():
                restyle(app.setStyleSheet, "")
            restyle(app.setStyle, native_style.new())
        elif not native and not _app_style_in_place(app):
            _app_style[0] = AppStyle()  # Fusion, with readable combo-box lists and dialogs (theme/style.py)
            restyle(app.setStyle, _app_style[0])
        if UI_FONT_FAMILY in load_fonts() and app.font().family() != UI_FONT_FAMILY:
            restyle(app.setFont, ui_font())
        restyle(app.setPalette, _palette(app))
        if native:
            # Qt posts the palette's change to the widgets. Only its style sheets would hand it on at once.
            restyle(QCoreApplication.sendPostedEvents, None, QEvent.Type.ApplicationPaletteChange)
            restyle(native_style.show, sheet)
        else:
            set_app_style_sheet(app, sheet)
    if theme is None:
        follow_system(app)
    last_apply_ms[0] = (time.perf_counter() - started) * 1e3
    signals.changed.emit(mode)
    return mode


def follow_system(app: QApplication) -> None:
    """While the setting is System, re-apply the theme when the platform's
    colour scheme changes."""
    if _followed:
        return
    _followed.append(app)

    def changed(*_args) -> None:
        if theme_setting() == "system":
            apply_theme(app, resolve_theme("system", app))

    app.styleHints().colorSchemeChanged.connect(changed)


def set_role(widget: QWidget, role: str | None = None, tone: str | None = None,
             badge: str | None = None, **properties) -> QWidget:
    """Give ``widget`` its look from the style sheet: a ``role``, a text
    ``tone``, a status ``badge`` or other style properties (``variant``,
    ``state``). None clears one. A widget already shown is re-polished, so
    a change of state shows at once. Returns ``widget``."""
    values = dict(role=role, tone=tone, badge=badge, **properties)
    changed = False
    for name, value in values.items():
        current = widget.property(name)
        if (current or None) != (value or None):
            widget.setProperty(name, value if value is not None else None)
            changed = True
    if changed and widget.testAttribute(Qt.WidgetAttribute.WA_WState_Polished):
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
    return widget
