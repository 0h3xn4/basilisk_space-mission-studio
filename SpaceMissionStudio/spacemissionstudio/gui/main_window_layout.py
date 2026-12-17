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
"""The window layout: docks' and splitters' saved state, the theme, own windows of views.

Part of :class:`gui.main_window.MainWindow` (a mixin of it, audit 2026-12 CQ-08):
the methods moved here unchanged and use the window's attributes as before."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QWidget
from pathlib import Path
import hashlib

from .breakout import BACK_TEXT
from .breakout import OPEN_TEXT
from .feedback import report
from .theme import apply_theme
from .theme import current_theme
from .theme import follow_system
from .theme import icon
from .theme import resolve_theme
from .theme import set_theme_setting
from .main_window_support import (_INSPECTOR_MIN_SCREEN_PX, _LAYOUT_VERSION, _NO_OWN_WINDOW)


class LayoutMixin:
    """The window layout: docks' and splitters' saved state, the theme, own windows of views."""

    def _breakout_text(self, view_id: str) -> str:
        title = dict(self._BREAKOUT_VIEWS)[view_id]  # before the views are registered too (START-1)
        detached = view_id in self.breakouts.ids() and self.breakouts.is_detached(view_id)
        return f"Bring back {title}" if detached else f"Open {title} in own window"

    def _breakout_actions(self, view_id: str) -> list:
        """The commands a view's window carries, so their shortcuts work there
        too: the global ones, Run and Cancel run, and those of the view's
        area (not Go to: they show an area of this window)."""
        area = self._BREAKOUT_AREAS.get(view_id)
        own = set(self.actions())
        return [command.action for command in self.commands
                if command.action in own and command.category != "Go"
                and (command.area in ("global", area) or command.id in ("run.run", "run.cancel"))]

    def _active_breakout_window(self) -> QWidget | None:
        """The view's own window that is active (or owns the active dialog), or None."""
        view_id = self.breakouts.detached_at(QApplication.activeWindow())
        return self.breakouts.window(view_id) if view_id is not None else None

    def _breakout_target(self) -> str | None:
        """The view Ctrl+Shift+D moves: that of the active window of its own,
        else the view (or its placeholder) shown in this window."""
        view_id = self.breakouts.detached_at(QApplication.activeWindow())
        if view_id is not None:
            return view_id
        if not self._scenario_open or not hasattr(self, "shell"):
            return None
        return self.breakouts.view_at(self.current_view())

    def _on_breakout_command(self) -> None:
        """View > Own Windows > Open in own window, or Bring back (Ctrl+Shift+D)."""
        view_id = self._breakout_target()
        if view_id is not None:
            self.breakouts.toggle(view_id)

    def _on_window_command(self) -> None:
        """View > Own Windows > Open <view> in own window, or Bring back <view>."""
        self.breakouts.toggle(self.sender().data())

    def _on_3d_layout_command(self) -> None:
        """View > 3D View > Show globe, Show map or Show globe and map."""
        self.mission_view_widget.set_layout(self.sender().data())
        self.show_view(self.mission_view_widget)

    def _on_breakout_changed(self, view_id: str, detached: bool) -> None:
        """A view moved: the commands say what they do now; Budgets takes its
        spacecraft picker along (the area's header stays here)."""
        if view_id == "map" and not detached and self.mission_view_widget.layout_mode() == "globe":
            self.mission_view_widget.set_layout("both")  # the map brought back is shown, beside the globe
        if view_id == "budgets":
            selector = self.budgets_views.selector
            if detached:
                self.budgets_views.corner_layout.insertWidget(0, selector)
            else:
                self.shell.page("budgets").add_widget(selector)
            selector.setVisible(self.budgets_views.spacecraft_combo.count() > 1)
        self._refresh_breakout_commands()
        self._apply_stale_banner()  # a view of a run in its own window carries the banners (HF-05)

    def _refresh_breakout_commands(self, *_args) -> None:
        if not hasattr(self, "commands") or "view.breakout" not in self.commands:
            return  # still being built
        for view_id in self.breakouts.ids():
            command_id = f"view.window.{view_id}"
            text = self._breakout_text(view_id)
            if self.commands.action(command_id).text() != text:
                self.commands.action(command_id).setText(text)
                self.commands.refresh_tooltip(command_id)
        target = self._breakout_target()
        text = BACK_TEXT if target is not None and self.breakouts.is_detached(target) else OPEN_TEXT
        if self.breakout_action.text() != text:
            self.breakout_action.setText(text)
            self.breakout_action.setIcon(icon("square-arrow-down-left" if text == BACK_TEXT else "external-link"))
            self.commands.refresh_tooltip("view.breakout")
        self.commands.set_available("view.breakout", "" if target is not None else _NO_OWN_WINDOW)

    def _layout_settings(self):
        from PySide6.QtCore import QSettings

        return QSettings(str(Path.home() / ".spacemissionstudio" / "layout.ini"), QSettings.Format.IniFormat)

    def _layout_splitters(self) -> dict:
        """The splitters a layout keeps, by name."""
        return {"scenario": self.scenario_editor.page_tree.splitter,
                "sequence": self.scenario_editor.mission_sequence_editor.splitter,
                "results": self.results_widget.splitter, "results_side": self.results_widget.side_splitter,
                "timeline": self.event_timeline_widget.splitter, "compare": self.compare_widget.content}

    def _layout_group(self) -> str | None:
        """The settings group of the open scenario's layout (M2b: the layout
        is kept per project), or None for a scenario not saved yet."""
        if self._current_path is None:
            return None
        key = hashlib.sha256(str(Path(self._current_path).resolve()).encode("utf-8")).hexdigest()[:16]
        return f"project-{key}"

    def _write_layout(self, settings, group: str) -> None:
        settings.beginGroup(group)
        away = getattr(self, "_docks_away_for_home", [])
        for dock in away:  # kept as they are outside Home, not as Home shows them
            dock.show()
        settings.setValue("state", self.saveState(_LAYOUT_VERSION))
        for dock in away:
            dock.hide()
        settings.setValue("rail_collapsed", self.shell.rail.collapsed)
        settings.setValue("menu_bar", self.menu_bar_action.isChecked())
        settings.setValue("status_details", self.status_details_action.isChecked())
        for name, splitter in self._layout_splitters().items():
            settings.setValue(f"splitter_{name}", splitter.saveState())
        if group.startswith("project-"):
            settings.setValue("path", str(self._current_path))  # for whoever reads the file
        settings.endGroup()

    def _read_layout(self, settings, group: str, panels: bool = True, splitters: bool = True) -> bool:
        """Apply the layout kept under ``group``; False when there is none.
        ``panels``: the panels, the rail, the menu bar and the status bar;
        ``splitters``: the views' splitters (once the views are built,
        START-1)."""
        settings.beginGroup(group)
        try:
            state = settings.value("state")
            if state is None:
                return False
            if panels:
                self.restoreState(state, _LAYOUT_VERSION)
                self.rail_collapse_action.setChecked(settings.value("rail_collapsed", False, type=bool))
                self.menu_bar_action.setChecked(settings.value("menu_bar", True, type=bool))
                self.status_details_action.setChecked(settings.value("status_details", False, type=bool))
            for name, splitter in (self._layout_splitters() if splitters else {}).items():
                saved = settings.value(f"splitter_{name}")
                if saved is not None:
                    splitter.restoreState(saved)
            return True
        finally:
            settings.endGroup()

    def _restore_layout(self, splitters: bool = True) -> None:
        """The saved window layout. ``splitters`` False: all but the views'
        splitters and own windows, which :meth:`_restore_splitters` restores
        once the views are built (START-1)."""
        settings = self._layout_settings()
        geometry = settings.value("window/geometry")
        if geometry is not None:
            self.restoreGeometry(geometry)
        if self._read_layout(settings, "window", splitters=splitters):
            self._inspector_width = -1  # the saved layout's Inspector width
        if splitters:
            self.breakouts.read_geometry(settings)  # the views' own windows, used when one opens

    def _restore_splitters(self) -> None:
        """The saved layout's view splitters and the views' own windows,
        once the views are built (START-1)."""
        settings = self._layout_settings()
        self._read_layout(settings, "window", panels=False)
        self.breakouts.read_geometry(settings)

    def _save_layout(self) -> None:
        """The window's layout, and the open project's (M2b)."""
        settings = self._layout_settings()
        settings.setValue("window/geometry", self.saveGeometry())
        self._write_layout(settings, "window")
        self.breakouts.write_geometry(settings)
        self._save_project_layout(settings)
        settings.sync()

    def _save_project_layout(self, settings=None) -> None:
        group = self._layout_group()
        if group is None:
            return
        settings = settings or self._layout_settings()
        self._write_layout(settings, group)
        settings.sync()

    def _restore_project_layout(self) -> None:
        """The open project's layout, when it has one; otherwise the layout
        stays as it is."""
        group = self._layout_group()
        if group is not None:
            self._read_layout(self._layout_settings(), group)

    def _on_theme_chosen(self) -> None:
        """A theme command (Settings > Appearance): remember the choice and apply it now."""
        value = self.sender().data()
        set_theme_setting(value)
        app = QApplication.instance()
        mode = resolve_theme(value, app)
        if mode != current_theme():
            apply_theme(app, mode)
        follow_system(app)
        report(self, f"Theme: {value}. It is the theme shown now.", kind="info")

    def reset_layout(self) -> None:
        """Reset layout: the panels and the rail as a new window has them."""
        self.restoreState(self._default_layout, _LAYOUT_VERSION)
        self._inspector_width = None  # fitted to the window again
        for dock in self._docks():
            dock.show()
        self._hide_default_panels()
        self.rail_collapse_action.setChecked(False)
        self.menu_bar_action.setChecked(True)

    def _hide_default_panels(self) -> None:
        """The panels a new window starts without (G8): Problems, which a
        new error opens, the Calculation panel, which Show calculation
        opens, and the Inspector in a window, or on a screen, narrower than
        _INSPECTOR_MIN_SCREEN_PX (UI audit UI-06). Ctrl+J and Ctrl+I show them."""
        self.problems_dock.hide()
        self.calculation_dock.hide()  # until a page's Show calculation
        screen = self.screen() or QApplication.primaryScreen()
        room = self.width() if screen is None else min(self.width(), screen.availableGeometry().width())  # [px]
        if room < _INSPECTOR_MIN_SCREEN_PX:
            self.side_dock.hide()
