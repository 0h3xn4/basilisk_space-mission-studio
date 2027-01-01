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
"""The GUI's theme: one source of truth for colour, type, spacing, icons
and plot styling (``docs/DESIGN.md``).

* :mod:`.tokens`: the colour tokens (the brief's table, plus what is
  derived from it) and the WCAG contrast pairs.
* :mod:`.typography`: font families, the size and weight scale, spacing,
  radii and motion.
* :mod:`.palettes`: the categorical chart palette.
* :mod:`.fonts`: the bundled Inter and JetBrains Mono, registered with Qt.
* :mod:`.icons`: the bundled Lucide icons, tinted from the tokens.
* :mod:`.qss`: the application style sheet, generated from the tokens.
* :mod:`.plotly_template`: the Plotly layout and plot-page CSS.
* :mod:`.apply`: :func:`apply_theme` (live), the ``changed`` signal and
  the theme setting.

No colour, font family or pixel size appears in GUI code outside this
package (``tests/gui/test_design_rules.py`` checks it): widgets read
:data:`TOKENS` (or the older role names in :data:`PALETTE`), pick a look
with :func:`set_role`, and redraw on ``signals.changed``.
"""

from __future__ import annotations

import weakref

from PySide6.QtCore import QObject
from shiboken6 import isValid

from . import palettes, plotly_template, tokens
from .apply import (THEMES, UI_SCALES, apply_theme, follow_system, last_apply_ms, reduce_motion, resolve_theme,
                    largest_fitting_ui_scale, set_app_style_sheet, set_reduce_motion, set_role, set_theme_setting,
                    set_ui_scale_setting, signals, system_reduces_motion, theme_setting, ui_scale_setting,
                    widgets_kept_alive)
from .fonts import FONTS_DIR, load_fonts, mono_font, numeric_font, tabular_figures_supported, ui_font
from .icons import action_icon, icon, step_icon
from .qss import stylesheet
from .state import DARK, DIM, LIGHT, PALETTE, ROLES, SERIES_COLORS, TOKENS, current as current_theme
from .state import select as select_palette
from .typography import (AREA_HEADER_HEIGHT, CONTENT_MAX_WIDTH_PX, CONTROL_HEIGHT, DIALOG_WIDTH, DOCK_TITLE_HEIGHT, FORM_SPACING,
                         FIELD_WIDTH, GROUP_TITLE_HEIGHT, HELP_NAV_WIDTH_PX, ICON_SIZE, INSPECTOR_MIN_WINDOW_PX, INSPECTOR_SHARE, INSPECTOR_WIDTH,
                         LABEL_COLUMN_MAX_PX,
                         MONO_FONT_FAMILY, PAGE_INSET, PAGE_SCROLL_MIN, PAGE_TREE_WIDTH, RADIUS, READING_WIDTH_PX, ROW_HEIGHT, SIZE, SPACE, TOAST,
                         TOP_BAR_COMPACT_BELOW, UI_FONT_FAMILY, WEB_FONT_STACK, WEB_MONO_STACK, WEIGHT,
                         WINDOW_MIN_SIZE)

_listeners: list = []  # weak references to the callbacks of on_change


def on_change(callback) -> None:
    """Call ``callback(mode)`` after every theme change. A bound method is
    held weakly and dropped once its object is gone, or (a widget) once
    Qt has deleted it, so a closed view never runs."""
    _listeners.append(weakref.WeakMethod(callback) if hasattr(callback, "__self__") else (lambda: callback))


def _notify(mode: str) -> None:
    live = [(ref, callback) for ref in _listeners if _alive(callback := ref())]
    _listeners[:] = [ref for ref, _callback in live]
    for _ref, callback in live:
        if _alive(callback):  # one called before it may have deleted its widget
            callback(mode)


def _alive(callback) -> bool:
    """Not when its object is gone, or Qt deleted the widget."""
    owner = getattr(callback, "__self__", None)
    return callback is not None and not (isinstance(owner, QObject) and not isValid(owner))


signals.changed.connect(_notify)


def colour(token: str) -> str:
    """The current ``#RRGGBB`` of ``token`` (or of a role name)."""
    return TOKENS[token] if token in TOKENS else PALETTE[token]


__all__ = [
    "AREA_HEADER_HEIGHT", "CONTENT_MAX_WIDTH_PX", "CONTROL_HEIGHT", "DARK", "DIALOG_WIDTH", "DIM", "DOCK_TITLE_HEIGHT",
    "FIELD_WIDTH", "FONTS_DIR", "HELP_NAV_WIDTH_PX",
    "ICON_SIZE", "INSPECTOR_MIN_WINDOW_PX", "INSPECTOR_SHARE", "INSPECTOR_WIDTH", "LABEL_COLUMN_MAX_PX", "LIGHT",
    "MONO_FONT_FAMILY", "PAGE_INSET", "PAGE_SCROLL_MIN", "PAGE_TREE_WIDTH", "PALETTE", "RADIUS", "READING_WIDTH_PX", "ROLES", "ROW_HEIGHT", "SERIES_COLORS",
    "FORM_SPACING", "GROUP_TITLE_HEIGHT", "SIZE", "SPACE", "THEMES", "TOAST", "TOKENS", "TOP_BAR_COMPACT_BELOW", "WINDOW_MIN_SIZE",
    "UI_FONT_FAMILY", "UI_SCALES", "WEB_FONT_STACK", "WEB_MONO_STACK", "WEIGHT", "action_icon", "apply_theme",
    "colour", "current_theme", "follow_system", "icon", "last_apply_ms", "load_fonts", "mono_font",
    "numeric_font", "on_change", "palettes", "plotly_template", "reduce_motion", "resolve_theme",
    "largest_fitting_ui_scale", "select_palette", "set_app_style_sheet", "set_reduce_motion", "set_role", "set_theme_setting", "set_ui_scale_setting", "signals",
    "system_reduces_motion",
    "step_icon", "stylesheet", "tabular_figures_supported", "theme_setting", "tokens", "ui_font", "widgets_kept_alive",
    "ui_scale_setting",
]
