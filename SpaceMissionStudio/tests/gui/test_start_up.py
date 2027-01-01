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

"""The window shows Home first (start-up review 2026-12, START-1): with
``defer_areas`` the main window builds its first screen (the rail, Home,
the top bar, the menus, the panels and the status bar), and the other
areas' screens once that screen is painted, or at once when something asks
for a part of them first. A window built so ends the same as a window
built in one step. The registry keeps a view's own action's place while
the view is not built (``ActionRegistry.reserve`` and ``adopt``)."""

import time

import pytest

pytestmark = pytest.mark.requires_gui

# Views of the other areas: none exists while only the first screen is built.
_VIEWS = ("scenario_editor", "results_widget", "power_workspace", "run_views", "thermal_workspace",
          "software_workspace", "settings_page", "data_panel_widget")


def _window(qtbot, monkeypatch, defer: bool):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow
    from PySide6.QtWebEngineCore import QWebEngineProfile  # after the app's modules, which set Chromium's flags

    # Without a screen, the first QQuickWidget of a process switches Qt Quick to its software renderer, and Qt
    # WebEngine started after that gives no page WebGL. Here that is the hidden stand-in (START-7), so the 3D View's
    # tests that come later in this process failed. With a screen there is no such switch.
    QWebEngineProfile.defaultProfile()
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False, defer_areas=defer)
    qtbot.addWidget(window)
    return window


def _menu_text(menu) -> list:
    """Each entry of ``menu`` and its submenus: its command id or text, enabled, its tooltip."""
    rows = []
    for action in menu.actions():
        if action.isSeparator():
            rows.append("-")
        elif action.menu() is not None:
            rows.append((action.text(), _menu_text(action.menu())))
        else:
            rows.append((action.objectName() or action.text(), action.isEnabled(), action.toolTip()))
    return rows


def _state(window) -> dict:
    """What a user can see and use of the window: its commands in order,
    the menus, the areas and their pages, the panels and the top bar."""
    commands = [(command.id, command.category, command.area, command.label, command.keys, command.tip,
                 command.unavailable, command.action.isEnabled(), command.action.toolTip(),
                 command.action in window.actions()) for command in window.commands]
    return {
        "commands": commands,
        "menus": [(menu.title(), _menu_text(menu)) for menu in window.menuBar().findChildren(type(
            window.menus["File"])) if menu.parent() is window.menuBar()],
        "areas": [(area.id, area.label, area.order, type(area.page.content).__name__, area.page.showing_empty,
                   area.page.header.isHidden(), len(area.page.buttons))
                  for area in window.shell.page_areas()],
        "current": window.shell.current_area(),
        "title": window.windowTitle(),
        "docks": [(dock.objectName(), dock.isHidden()) for dock in window._docks()],
        "top bar": (window.top_bar.title_label.text() if hasattr(window.top_bar, "title_label") else None,
                    window.run_action.isEnabled(), window.save_action.isEnabled()),
        "status": window.statusBar().currentMessage(),
        "breakouts": window.breakouts.ids(),
    }


def test_the_first_screen_shows_home_before_the_other_areas_are_built(qtbot, monkeypatch):
    """With defer_areas, the window has its rail, Home, the top bar, the
    menus and the "no scenario open" state of every work area, and none of
    the other areas' views yet. Shown, it builds them once it is painted."""
    window = _window(qtbot, monkeypatch, defer=True)
    assert not window.fully_built
    built = vars(window)
    assert not [name for name in _VIEWS if name in built]
    assert window.shell.current_area() == "home"
    assert window.shell.page("home").content is window.load_scenario_widget
    for area_id in window._SCENARIO_AREAS:
        page = window.shell.page(area_id)
        assert page.content is None and page.showing_empty, area_id
    assert window.shell.page("settings").content is None
    assert [window.menus[title].title().replace("&", "") for title in
            ("File", "Edit", "View", "Go", "Run", "Tools", "Help")] == \
        ["File", "Edit", "View", "Go", "Run", "Tools", "Help"]
    assert not window.run_action.isEnabled() and not window.save_action.isEnabled()
    assert not window.run_mode_button.isEnabled()  # as _set_scenario_open(False) leaves it
    assert window.windowTitle() == "SpaceMissionStudio – no scenario open"
    window.show()
    qtbot.waitUntil(lambda: window.fully_built, timeout=30_000)
    assert all(name in vars(window) for name in _VIEWS)
    assert window.shell.page("results").content is window.results_views
    assert window.shell.page("settings").content is window.settings_page


def test_a_part_of_the_rest_asked_for_first_builds_the_rest_at_once(qtbot, monkeypatch):
    """Code that needs a view before the window is painted (a command, a
    signal, a test) finds the window whole: asking for the view builds the
    rest first, once. A name the window never has is still an error."""
    window = _window(qtbot, monkeypatch, defer=True)
    assert window.results_widget is window.results_views.widget(1)
    assert window.fully_built
    with pytest.raises(AttributeError, match="no_such_part"):
        window.no_such_part  # noqa: B018 -- the attribute access is the test
    window.finish_building()  # a second call does nothing
    assert window.fully_built


def test_a_window_built_in_two_steps_ends_as_one_built_at_once(qtbot, monkeypatch):
    """The commands (their order, text, keys, state and tooltips), the
    menus, the areas, the panels and the top bar are the same whether the
    window builds the rest after its first paint or in one step."""
    at_once = _window(qtbot, monkeypatch, defer=False)
    in_two_steps = _window(qtbot, monkeypatch, defer=True)
    in_two_steps.finish_building()
    assert _state(in_two_steps) == _state(at_once)
    assert not in_two_steps.commands.reserved()


def test_the_first_screen_s_window_is_made_for_the_web_views_to_come(qtbot, monkeypatch):
    """START-7: the rest holds web views (a QQuickWidget each), which need
    an OpenGL, Direct3D or Metal window. The first screen holds a hidden
    stand-in of that kind, so the window is made right when it is shown and
    not made again when the views arrive (a flicker and a lost keyboard
    focus on X11 and Windows). Once the views are in, the stand-in goes."""
    from PySide6.QtQuickWidgets import QQuickWidget

    window = _window(qtbot, monkeypatch, defer=True)
    stand_ins = window.findChildren(QQuickWidget)
    assert len(stand_ins) == 1 and stand_ins[0].isHidden()
    window.finish_building()
    assert "_web_surface_stand_in" not in vars(window)
    qtbot.waitUntil(lambda: stand_ins[0] not in window.findChildren(QQuickWidget), timeout=5_000)


def test_what_waits_for_the_whole_window_runs_after_it_is_built(qtbot, monkeypatch):
    """when_built: a callback waits for the rest of the window and then
    runs from the event loop; once built, it is queued at once."""
    window = _window(qtbot, monkeypatch, defer=True)
    calls = []
    window.when_built(lambda: calls.append(window.fully_built))
    qtbot.wait(10)
    assert calls == []
    window.show()
    qtbot.waitUntil(lambda: calls == [True], timeout=30_000)
    window.when_built(lambda: calls.append("again"))
    qtbot.waitUntil(lambda: calls == [True, "again"], timeout=5_000)


def test_the_rest_is_built_in_steps_with_the_event_loop_in_between(qtbot, monkeypatch):
    """RESP-6: after Home is painted, the event loop takes its turn many
    times while the rest is built, so the window repaints and follows the
    mouse (in one go, the rest held it for about 2 s). Counted, not timed."""
    from PySide6.QtCore import QTimer

    window = _window(qtbot, monkeypatch, defer=True)
    turns = []
    timer = QTimer(window)
    timer.timeout.connect(lambda: window._rest is not None and turns.append(window._build_step))
    timer.start(0)
    window.show()
    qtbot.waitUntil(lambda: window.fully_built, timeout=30_000)
    assert len(turns) >= 20 and set(turns) == {"waiting"}
    assert window._rest is None  # nothing of the build is kept


@pytest.mark.parametrize("what", ["a click", "a key"])
def test_a_click_or_a_key_during_the_build_meets_the_whole_window(qtbot, monkeypatch, what):
    """RESP-6: what the user does while the rest is built waits for what is
    left of it, so no command and no page is met half built."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    window = _window(qtbot, monkeypatch, defer=True)
    window.show()
    qtbot.waitUntil(lambda: window._rest is not None, timeout=10_000)
    assert not window.fully_built
    if what == "a click":  # on the window header's free space
        QTest.mousePress(window.windowHandle(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         QPoint(window.width() // 2, 3))
    else:
        QTest.keyPress(window.windowHandle(), Qt.Key.Key_Shift)
    assert window.fully_built
    assert window.shell.page("results").content is window.results_views


def test_the_saved_runs_read_during_the_build_wait_for_the_results_page(qtbot, monkeypatch):
    """RESP-6: the saved runs are read in a worker that can end while the
    rest is built. They are listed once the Results page is there, and do
    not make the window build the rest at once."""
    window = _window(qtbot, monkeypatch, defer=True)
    listed = []
    monkeypatch.setattr(type(window), "_refresh_history", lambda self: listed.append(self.fully_built))
    window.show()
    qtbot.waitUntil(lambda: "run_history" in vars(window), timeout=10_000)
    window.run_history.loaded.emit()
    assert not window.fully_built
    qtbot.waitUntil(lambda: True in listed, timeout=30_000)
    assert window.fully_built


def test_the_app_shows_home_first_unless_it_opens_a_file():
    """gui.app.main builds the window in two steps, and in one step when it
    opens a file given to it (the file opens in the other areas at once)."""
    import inspect

    from spacemissionstudio.gui.app import main

    source = inspect.getsource(main)
    assert "MainWindow() if scenario is not None else MainWindow(defer_areas=True)" in source
    assert "window.when_built(window.start_up)" in source


def test_the_first_screen_takes_a_small_part_of_the_whole_window_s_time(qtbot, monkeypatch, app_look):
    """The timing check of START-1: with the app's look (its style sheet
    makes the build slow, see the decision), the first screen is built in
    well under half the time of the whole window (measured on Linux, 4
    CPUs: 0.35 s of about 2.0 s, Home painted 1.0 s after the process
    starts instead of 2.65 s). A ratio, not seconds, so a slower runner
    does not change the result; the best of three of each (decision
    TEST-1)."""
    first, whole = [], []
    for _ in range(3):
        start = time.perf_counter()
        window = _window(qtbot, monkeypatch, defer=True)
        first.append(time.perf_counter() - start)
        window.finish_building()
        whole.append(time.perf_counter() - start)
        window.close()
    assert min(first) < 0.4 * min(whole), (first, whole)


def test_a_reserved_command_keeps_its_place_for_the_view_s_action(qtbot):
    """reserve(): the command's place in the registry and in a menu, with a
    disabled stand-in; adopt(): the view's own action in that place, as add()
    would register it, the view's own text and tooltip kept when asked."""
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import QMenu, QWidget

    from spacemissionstudio.gui.actions import ActionRegistry

    owner = QWidget()
    qtbot.addWidget(owner)
    registry = ActionRegistry(owner)
    registry.add("file.new", "&New", None, category="File", area="global")
    stand_in = registry.reserve("view.thing", "Thing", None, category="View", area="global", shortcut="Ctrl+T",
                                tip="Does the thing.")
    registry.add("file.quit", "&Quit", None, category="File", area="global")
    menu = QMenu()
    for command in registry:
        menu.addAction(command.action)
    assert not stand_in.isEnabled() and registry.reserved() == ["view.thing"]

    view = QWidget()
    qtbot.addWidget(view)
    own = QAction("The thing", view)
    own.setToolTip("The view's own words.")
    assert registry.adopt("view.thing", own, text=own.text()) is own
    assert [command.id for command in registry] == ["file.new", "view.thing", "file.quit"]
    assert registry.action("view.thing") is own and menu.actions()[1] is own and stand_in not in menu.actions()
    assert own in owner.actions() and stand_in not in owner.actions()
    assert registry["view.thing"].keys == "Ctrl+T" and own.text() == "The thing"
    assert own.toolTip() == "The thing (Ctrl+T)\nDoes the thing."
    assert registry.reserved() == []
    with pytest.raises(KeyError):
        registry.adopt("view.thing", own)


def test_the_window_s_modules_do_not_load_basilisk():
    """Basilisk takes a third of a second to load: a run loads it, or the
    warm-up after the window is shown, and not the start (decision FAST-3)."""
    import subprocess
    import sys

    code = "import sys; import spacemissionstudio.gui.main_window; print('Basilisk' in sys.modules)"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=240)  # [s]
    assert done.returncode == 0, done.stderr
    assert done.stdout.split()[-1] == "False"
