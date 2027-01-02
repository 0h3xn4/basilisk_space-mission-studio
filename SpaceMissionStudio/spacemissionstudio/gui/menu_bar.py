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

"""The main window's menu bar: File, Edit, View, Go, Run, Tools and Help.

Every item is a command of the action registry (:mod:`gui.actions`), the
same :class:`QAction` the command palette, the top bar, the area headers
and the shortcut list use. A menu item, a shortcut and a button therefore
cannot disagree: they share one text, one shortcut and one enabled state.

:data:`MENUS` lays the menus out. An entry is a command id, ``"-"`` for a
separator, ``(title, entries)`` for a submenu, or :data:`RECENT` for the
recent scenarios. ``tests/gui/test_menu_bar.py`` checks that every
registered command is in a menu once, so a new command needs a place
here.

A command placed here but not registered yet (the Go command of a
workspace that comes later, gui.shell.RAIL_AREAS) is left out of the
menu; :func:`place_command` puts it in its place once it is registered.
"""

from __future__ import annotations

import weakref
from collections.abc import Callable, Sequence
from typing import Union

from PySide6.QtWidgets import QMenu, QMenuBar

from . import recent_files
from .actions import ActionRegistry

RECENT = "@recent"  # File > Open Recent: the recent scenario files

Entry = Union[str, tuple[str, Sequence["Entry"]]]

MENUS: tuple[tuple[str, tuple[Entry, ...]], ...] = (
    ("&File", ("file.new", "file.open", ("Open &Recent", (RECENT,)), "file.continue", "-",
               "file.save", "file.save_as", "-",
               "file.change_history", "file.export_script", "file.import_script", "-",
               "tools.ccsds_export", "file.export_oem", "file.export_budget_report", "file.export_bundle",
               "file.export_comparison", "-", "file.export_project", "file.import_project",
               "file.open_ephemeris", "-",
               "file.reproduce_bundle", "-",
               "file.quit")),
    ("&Edit", ("edit.undo", "edit.redo", "-", "edit.settings")),
    ("&View", ("view.inspector", "view.calculation", "view.how_computed", "view.problems", "view.explain", "-",
               ("Own &Windows", ("view.breakout", "-", "view.window.3d_view", "view.window.thermal",
                                 "view.window.map")),
               ("&3D View", ("view.3d_view.globe", "view.3d_view.map", "view.3d_view.both")), "-",
               "view.menu_bar", "view.status_details", "view.rail_icons", "-",
               "view.theme.system", "view.theme.light", "view.theme.dark", "view.theme.dim", "-",
               "view.reset_layout", "-",
               "help.palette")),
    # The areas in rail order (gui.shell.RAIL_AREAS); the workspaces' entries show once each is on the rail.
    ("&Go", ("go.home", "go.scenario", "go.run", "go.results", "go.model", "go.orbit", "go.attitude",
             "go.power", "go.comms", "go.thermal", "go.software", "go.timeline", "go.reports", "-",
             ("&Time Cursor", ("cursor.next_sample", "cursor.previous_sample", "cursor.ten_samples_on",
                               "cursor.ten_samples_back", "-", "cursor.next_event", "cursor.previous_event", "-",
                               "cursor.start_of_the_run", "cursor.end_of_the_run", "-",
                               "run.clear_cursor")))),
    ("&Run", ("run.run", "run.cancel", "-",
              ("Run &Mode", ("run.mode.single", "run.mode.monte_carlo", "run.mode.sweep", "run.mode.solve",
                            "run.mode.sil")),
              ("&Debug", ("run.mode.debug", "-", "run.debug.continue", "run.debug.pause", "run.debug.step",
                          "run.debug.run_to")),
              "run.live_plot", "-",
              "analyses.end_of_life", "analyses.budget", "analyses.design_checks", "analyses.thermal", "analyses.plan", "-",
              "run.open_monte_carlo", "run.monte_carlo_case")),
    ("&Tools", ("tools.model_3d", "tools.flight_software", "tools.firmware",
                ("Firmware &Tests", ("software.new_firmware_test", "software.build_firmware",
                                     "software.run_firmware_tests")), "-",
                ("&Scenario", ("scenario.add_spacecraft", "scenario.spacecraft_from_template",
                               "scenario.save_satellite", "-",
                               "scenario.generate_constellation", "scenario.generate_phasing_formation",
                               "scenario.generate_roe_formation", "-", "scenario.add_ground_station", "-",
                               "scenario.add_operations", "scenario.add_activity_type", "scenario.add_target",
                               "scenario.add_request", "scenario.add_what_if")),
                ("&Budgets", ("budgets.add_item", "budgets.remove_item", "-", "budgets.copy_csv")),
                ("&Pointing Budget", ("budgets.pointing.add_budget", "-", "budgets.pointing.add_requirement",
                                      "budgets.pointing.remove_requirement", "-",
                                      "budgets.pointing.add_contributor", "budgets.pointing.remove_contributor",
                                      "budgets.pointing.add_sensors", "budgets.pointing.add_wheel_jitter")), "-",
                "tools.link_budget", "-", "tools.ccsds_check", "-",
                "tools.reference_data", "run.check_data", "tools.space_weather_file")),
    ("&Help", ("help.manual", "help.how_computes", "help.pdf_documents", "help.template_files", "help.shortcuts", "-",
               "help.disclaimer", "help.licences", "help.about")),
)


def command_ids(entries: Sequence[Entry] = None) -> list[str]:
    """Every command id :data:`MENUS` places, in menu order (with repeats,
    so a test can find one placed twice)."""
    if entries is None:
        entries = [entry for _title, menu in MENUS for entry in menu]
    ids: list[str] = []
    for entry in entries:
        if isinstance(entry, tuple):
            ids.extend(command_ids(entry[1]))
        elif entry not in ("-", RECENT):
            ids.append(entry)
    return ids


def build_menu_bar(menu_bar: QMenuBar, registry: ActionRegistry,
                   open_recent: Callable[[object], object]) -> dict[str, QMenu]:
    """Fill ``menu_bar`` from :data:`MENUS` with the registry's actions;
    ``open_recent`` gets the action of a file picked under File > Open
    Recent (its path is the action's data, None for Clear the List). Returns
    each menu and submenu by its title without the ampersand."""
    menus: dict[str, QMenu] = {}
    for title, entries in MENUS:
        menu = menu_bar.addMenu(title)
        menu.setObjectName(f"menu.{title.replace('&', '').lower()}")
        menus[title.replace("&", "")] = menu
        _fill(menu, entries, registry, open_recent, menus)
    return menus


def _fill(menu: QMenu, entries: Sequence[Entry], registry: ActionRegistry, open_recent, menus: dict) -> None:
    """A module function, not a closure: a nested function calling itself is
    a reference cycle, which kept ``open_recent`` (and so the window) alive
    until a garbage collection."""
    for entry in entries:
        if entry == "-":
            menu.addSeparator()
        elif entry == RECENT:
            RecentMenu.attach(menu, open_recent)
        elif isinstance(entry, tuple):
            title, children = entry
            submenu = menu.addMenu(title)
            submenu.setObjectName(f"menu.{title.replace('&', '').lower().replace(' ', '_')}")
            menus[title.replace("&", "")] = submenu
            _fill(submenu, children, registry, open_recent, menus)
        elif entry in registry:  # else not registered yet: place_command puts it here later
            menu.addAction(registry.action(entry))


def _path_to(command_id: str, entries: Sequence[Entry], titles: tuple[str, ...] = ()):
    """(the titles of the menus down to ``command_id``, the entries of its
    menu), or None when :data:`MENUS` does not place it."""
    for entry in entries:
        if isinstance(entry, tuple):
            found = _path_to(command_id, entry[1], titles + (entry[0],))
            if found is not None:
                return found
        elif entry == command_id:
            return titles, entries
    return None


def place_command(menus: dict[str, QMenu], registry: ActionRegistry, command_id: str) -> bool:
    """Put ``command_id``, registered after the menu bar was built (a
    workspace's Go command), in its place of :data:`MENUS`: before the
    next entry of its menu that the menu holds (a command, a separator, a
    submenu), else at the menu's end. ``menus``: what
    :func:`build_menu_bar` returned. False when :data:`MENUS` does not
    place it."""
    found = None
    for title, entries in MENUS:
        found = _path_to(command_id, entries, (title,))
        if found is not None:
            break
    if found is None:
        return False
    titles, entries = found
    entries = list(entries)
    menu = menus[titles[-1].replace("&", "")]
    action = registry.action(command_id)
    shown = menu.actions()
    if action in shown:
        return True
    separators = [item for item in shown if item.isSeparator()]
    before = None
    position = entries.index(command_id)
    for entry in entries[position + 1:]:
        if entry == "-":  # the separator after the group: the n-th of the menu
            number = entries[:entries.index(entry, position + 1)].count("-")
            before = separators[number] if number < len(separators) else None
        elif isinstance(entry, tuple):
            submenu = menus.get(entry[0].replace("&", ""))
            before = submenu.menuAction() if submenu is not None else None
        elif entry != RECENT and entry in registry and registry.action(entry) in shown:
            before = registry.action(entry)
        if before is not None:
            break
    if before is None:
        menu.addAction(action)
    else:
        menu.insertAction(before, action)
    return True


class RecentMenu:
    """File > Open Recent: the recent scenarios, read from the settings each
    time the menu opens, so it agrees with Home's list. A file's action
    carries its path as data; ``open_recent`` gets the action triggered
    (a bound method: a lambda holding the window on a child's signal keeps
    the window alive past its close, see gui.actions)."""

    @staticmethod
    def attach(menu: QMenu, open_recent: Callable[[object], object]) -> None:
        menu.aboutToShow.connect(lambda: RecentMenu.refresh(menu))
        # Weakly: a bound method of the window on a child's signal kept the
        # window alive after it closed, to be freed by a later collection in
        # whatever thread ran it (a segfault, tests/gui/test_help.py alone).
        target = weakref.WeakMethod(open_recent) if hasattr(open_recent, "__self__") else (lambda: open_recent)
        menu.triggered.connect(lambda action: (target() or (lambda _action: None))(action))
        RecentMenu.refresh(menu)

    @staticmethod
    def refresh(menu: QMenu) -> None:
        menu.clear()
        paths = [path for path in recent_files.recent() if path.is_file()]
        names = [path.name for path in paths]
        for number, path in enumerate(paths, start=1):
            shown = path.name
            if names.count(path.name) > 1:  # two studies' scenario.json: say which folder (audit UX-17)
                shown += f" ({recent_files.folder_text(path)})"
            name = shown.replace("&", "&&")  # a literal ampersand, not a mnemonic
            action = menu.addAction(f"&{number} {name}" if number < 10 else name)
            action.setStatusTip(str(path))
            action.setToolTip(str(path))
            action.setData(str(path))
        if not paths:
            menu.addAction("No recent scenarios").setEnabled(False)
        menu.addSeparator()
        clear = menu.addAction("&Clear the List")
        clear.setStatusTip("Takes the scenarios off the list but the pinned ones; the files stay.")
        clear.setEnabled(bool(recent_files.unpinned()))
        clear.triggered.connect(recent_files.clear)
