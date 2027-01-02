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
"""The app's preferences (2027-01, decisions PREF-1 to PREF-8): what is
kept, the preferences file, and that each one does what Settings says,
on a main window where it needs one."""

import json
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture(autouse=True)
def _cores_as_before(monkeypatch):
    """The cores kept free are an environment variable of the process: back after each test."""
    from spacemissionstudio.schema.scenario import CORES_FREE_ENV

    monkeypatch.setenv(CORES_FREE_ENV, "0")


@pytest.fixture
def window(qtbot):
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    window._confirm_discard_unsaved = lambda: True
    qtbot.addWidget(window)
    window.resize(1280, 800)  # [px]
    window.show()
    yield window
    window._mark_clean()


def _page(window, section):
    window.show_settings(section)
    return window.settings_page


# -- what is kept ---------------------------------------------------------------------------------

def test_a_preference_starts_at_todays_behaviour():
    """Nothing changes for a user who sets nothing."""
    from spacemissionstudio.gui import preferences as p

    assert {key: p.value(key) for key in (p.SAVE_FIRST, p.WHEN_DONE, p.TELL_ME, p.CORES_FREE, p.KEEP_RUNS, p.KEEP_GB,
                                          p.TIME_AXIS, p.PLOT_COLOURS, p.FILES_FOLDER)} == {
        p.SAVE_FIRST: False, p.WHEN_DONE: "results", p.TELL_ME: "no", p.CORES_FREE: 0, p.KEEP_RUNS: 20, p.KEEP_GB: 2,
        p.TIME_AXIS: "elapsed", p.PLOT_COLOURS: "shown", p.FILES_FOLDER: ""}
    assert p.plot_size() == (700, 450)  # [px]


def test_every_preference_is_read_back_as_it_was_kept():
    """Also a number and a yes or no, which the ini file holds as text; a
    value that is none of the choices is refused."""
    from spacemissionstudio.gui import preferences as p

    for key, preference in p.PREFERENCES.items():
        chosen = preference.values[-1] if preference.values else ("/data" if key == p.FILES_FOLDER
                                                                  else not preference.default)
        p.set_value(key, chosen)
        assert p.value(key) == chosen and type(p.value(key)) is type(preference.default), key
    with pytest.raises(ValueError, match="no value"):
        p.set_value(p.KEEP_RUNS, 7)


def test_a_damaged_setting_falls_back_to_the_default():
    """A value of the wrong kind in the settings file reads as the default."""
    from spacemissionstudio.gui import preferences as p

    p._settings().setValue(p.KEEP_RUNS, "all of them")
    assert p.value(p.KEEP_RUNS) == 20


def test_the_preferences_file_carries_choices_and_shortcuts_to_another_computer(tmp_path, monkeypatch):
    """Save on one computer, load on another: the choices and the own
    shortcuts arrive, what the file does not name goes back to its default,
    and what belongs to a computer (its folder) stays."""
    from spacemissionstudio.gui import preferences as p

    p.set_value(p.KEEP_RUNS, 100)
    p.set_value(p.FILES_FOLDER, str(tmp_path))
    p.set_shortcut("run.run", "F5")
    path = tmp_path / "mine.json"
    p.save_file(path)
    written = json.loads(path.read_text(encoding="utf-8"))
    assert written["preferences"] == {p.KEEP_RUNS: 100} and written["shortcuts"] == {"run.run": "F5"}
    assert str(tmp_path) not in path.read_text(encoding="utf-8")

    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.setattr(Path, "home", lambda: other)
    p.set_value(p.TIME_AXIS, "epoch")
    p.set_value(p.FILES_FOLDER, str(other))
    p.set_shortcut("file.save", "F9")
    assert p.load_file(path) == []
    assert p.value(p.KEEP_RUNS) == 100 and p.value(p.TIME_AXIS) == "elapsed"
    assert p.value(p.FILES_FOLDER) == str(other)
    assert p.shortcuts() == {"run.run": "F5"}


@pytest.mark.parametrize("text, reason", [
    ("not json", "cannot be read"), ("[]", "not a preferences file"), ('{"format": "other"}', "not a preferences file"),
    ('{"format": "spacemissionstudio-preferences", "version": 2}', "newer version"),
    ('{"format": "spacemissionstudio-preferences", "version": 1, "preferences": 3}', "damaged"),
    ("[" * 200000, "cannot be read"), (" " * 2_000_000, "too large")])
def test_a_file_that_is_no_preferences_file_changes_nothing(tmp_path, text, reason):
    """The load is refused with the reason, and each preference stays as it was."""
    from spacemissionstudio.gui import preferences as p

    p.set_value(p.KEEP_RUNS, 50)
    path = tmp_path / "x.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(p.PreferencesError, match=reason):
        p.load_file(path)
    assert p.value(p.KEEP_RUNS) == 50


def test_an_entry_that_does_not_fit_is_left_out_and_named(tmp_path):
    """A file can come from anywhere: a wrong value, an unknown name, a
    folder or a key that is none does not get into the settings."""
    from spacemissionstudio.gui import preferences as p

    path = tmp_path / "x.json"
    path.write_text(json.dumps({"format": p.FILE_FORMAT, "version": 1, "preferences": {
        p.KEEP_RUNS: 1_000_000, p.TIME_AXIS: "epoch", p.FILES_FOLDER: "//server/share", "fil/compiler": "/bin/rm",
        p.CORES_FREE: True}, "shortcuts": {"run.run": "F5", "file.save": "no such key", "file.open": 3}}),
        encoding="utf-8")
    assert sorted(p.load_file(path)) == sorted([p.KEEP_RUNS, p.FILES_FOLDER, "fil/compiler", p.CORES_FREE,
                                                "file.save", "file.open"])
    assert p.value(p.TIME_AXIS) == "epoch" and p.value(p.KEEP_RUNS) == 20 and p.value(p.FILES_FOLDER) == ""
    assert p.shortcuts() == {"run.run": "F5"}


# -- the page ------------------------------------------------------------------------------------

def test_the_section_list_goes_to_each_section_and_follows_the_scrolling(window, qtbot):
    """A click on a section scrolls to it, and the list marks the section in view."""
    page = _page(window, "appearance")
    titles = [title for _key, title in page.sections()]
    assert [page.section_list.item(row).text() for row in range(page.section_list.count())] == titles
    page.section_list.setCurrentRow(titles.index("Plots"))
    qtbot.waitUntil(lambda: 0 <= page._top_of("plots") - page.verticalScrollBar().value() <= 30)
    page.verticalScrollBar().setValue(0)  # the user scrolls back
    assert page.section_list.currentItem().text() == "Appearance"
    window.show_settings("about")  # too short to reach the top of the page
    qtbot.wait(80)  # [ms] after the second look at the layout
    assert page.section_list.currentItem().text() == "About"


def test_find_a_setting_keeps_the_sections_that_have_the_words(window, qtbot):
    """By a label, a tooltip or a command's name; a section asked for by
    name shows all of them again; no match says where else to look."""
    page = _page(window, "appearance")

    def shown():
        return [key for key, part in page.section_parts.items() if part.isVisible()]

    page.find_edit.setText("monte carlo batches")
    assert shown() == ["runs"]
    page.find_edit.setText("save as")
    assert "keyboard" in shown() and "about" not in shown()
    page.find_edit.setText("zebra")
    assert shown() == [] and page.nothing_found.isVisible() and "zebra" in page.nothing_found.text()
    window.show_settings("network")
    assert page.find_edit.text() == "" and len(shown()) == len(page.sections())


def test_a_narrow_page_leaves_the_section_list_out(window, qtbot):
    """Its room goes to the settings, and no section stays hidden by words
    that nobody can see."""
    page = _page(window, "appearance")
    page.find_edit.setText("monte carlo")
    page.resize(500, 600)  # [px]
    assert not page.section_list.isVisible() and page.viewportMargins().left() == 0
    assert all(not part.isHidden() for part in page.section_parts.values())
    page.resize(1100, 600)  # [px]
    assert page.section_list.isVisible()


def test_the_palette_finds_every_setting_and_puts_the_focus_on_it(window, qtbot):
    """Ctrl+K, a word of the setting, Enter: the page, and its control."""
    entries = {entry.label: entry for entry in window.palette_entries()}
    for label in ("Settings > Runs > Cores to keep free", "Settings > Plots > Exported colours",
                  "Settings > Appearance > Theme", "Settings > Start and files > Your files"):
        assert label in entries
    assert "3D view" in entries["Settings > Runs > When it ends, open"].keywords
    window.activateWindow()
    qtbot.waitUntil(window.isActiveWindow)
    entries["Settings > Plots > Exported colours"].run()
    page = window.settings_page
    assert page.isVisible()
    assert window.focusWidget() is page.preference_controls["export/plot_colours"]


def test_home_has_a_settings_button(window, qtbot):
    """The gear of the rail has no word beside it: Home says it."""
    window.shell.show_area("home")
    button = window.load_scenario_widget.settings_button
    assert button.isVisible() and button.text() == "Settings" and "Ctrl+," in button.toolTip()
    button.click()
    assert window.settings_page.isVisible()


# -- files and runs --------------------------------------------------------------------------------

def test_the_folder_for_my_files_is_where_a_new_scenario_is_saved(window, tmp_path, monkeypatch):
    """Save as, and the first dialog after a start, begin in the chosen
    folder; a folder that is gone is as none chosen; one that is not there
    is refused."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui import file_places

    folder = tmp_path / "missions"
    folder.mkdir()
    page = _page(window, "files")
    page.folder_edit.setText(str(folder / "typo"))
    page.folder_edit.editingFinished.emit()
    assert page.folder_note.text().startswith("Not changed") and file_places.home() == tmp_path
    page.folder_edit.setText(str(folder))
    page.folder_edit.editingFinished.emit()
    asked = []
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args, **_kw: (asked.append(args[2]), ("", ""))[1])
    window.on_new()
    window.on_save_as()
    assert Path(asked[0]).parent == folder and file_places._first_folder() == folder
    folder.rmdir()
    assert file_places.home() == tmp_path


def test_save_first_writes_the_changes_before_the_run(window, tmp_path, monkeypatch):
    """Off, Run leaves the file alone; on, the file holds what runs; a
    template is never written, and a save that fails starts no run."""
    from spacemissionstudio.gui import preferences as p

    path = tmp_path / "mine.json"
    path.write_bytes((_TEMPLATES / "01_two_body_circular_orbit.json").read_bytes())
    assert window.open_path(path)
    started = []
    monkeypatch.setattr(window, "_launch_run", lambda **_kw: started.append(json.loads(path.read_text())["name"]))
    window.scenario_editor.name_edit.setText("changed")
    window.on_run()
    assert started[-1] != "changed"
    p.set_value(p.SAVE_FIRST, True)
    window.on_run()
    assert started[-1] == "changed" and not window._dirty
    window.scenario_editor.name_edit.setText("again")
    monkeypatch.setattr(window, "on_save", lambda: None)  # a save that does not go through
    window.on_run()
    assert len(started) == 2
    monkeypatch.undo()


def test_when_a_run_ends_the_view_chosen_opens(window, qtbot):
    """Its results, its 3D view, or the page stays; a batch's own view has
    no 3D view, and its tab is there although the page stays."""
    from spacemissionstudio.gui import preferences as p

    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    window.shell.show_area("scenario")
    p.set_value(p.WHEN_DONE, "stay")
    window._show_run_view(window.results_widget)
    window._show_monte_carlo_tab(window._show_run_view)
    assert window.shell.current_area() == "scenario"
    assert window.results_views.indexOf(window.monte_carlo_results_widget) >= 0
    p.set_value(p.WHEN_DONE, "3d")
    window._show_run_view(window.results_widget)
    assert window.mission_view_widget.isVisible()
    window._show_monte_carlo_tab(window._show_run_view)
    assert window.monte_carlo_results_widget.isVisible()
    p.set_value(p.WHEN_DONE, "results")
    window._show_run_view(window.results_widget)
    assert window.results_widget.isVisible()


@pytest.mark.parametrize("choice, in_front, expected", [
    ("no", False, []), ("taskbar", False, ["alert"]), ("sound", False, ["alert", "beep"]), ("sound", True, [])])
def test_the_end_of_a_run_is_told_while_another_program_is_in_front(window, monkeypatch, choice, in_front, expected):
    """Each choice marks the app or plays the sound, and only when a run ended."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui import preferences as p

    told = []
    monkeypatch.setattr(QApplication, "alert", staticmethod(lambda *_args: told.append("alert")))
    monkeypatch.setattr(QApplication, "beep", staticmethod(lambda: told.append("beep")))
    monkeypatch.setattr(QApplication, "activeWindow", staticmethod(lambda: window if in_front else None))
    p.set_value(p.TELL_ME, choice)
    window._stop_busy("Ready.")  # no run ended
    assert told == []
    window._stop_busy("Run 1 complete.", "done", "Done")
    assert told == expected


def test_cores_kept_free_limit_the_processes_of_a_batch(window, monkeypatch):
    """And at least one works. The finding on a Monte Carlo that asks for
    more says why it gets fewer."""
    import os

    from spacemissionstudio.engine.scenario_checks import _monte_carlo_warnings
    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.schema.scenario import load_scenario, usable_cpu_count, usable_thread_count

    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    assert usable_thread_count(16) == 8
    combo = _page(window, "runs").preference_controls[p.CORES_FREE]
    combo.setCurrentIndex(combo.findData(2))
    assert p.value(p.CORES_FREE) == 2 and usable_cpu_count() == 6 and usable_thread_count(16) == 6
    assert usable_thread_count(4) == 4
    combo.setCurrentIndex(combo.findData(8))
    assert usable_cpu_count() == 1
    combo.setCurrentIndex(combo.findData(2))
    scenario = load_scenario(_TEMPLATES / "09_monte_carlo_dispersion_analysis.json")
    scenario.monte_carlo.thread_count = 16
    assert any("keeps 2 free" in str(finding) for finding in _monte_carlo_warnings(scenario))


def test_the_store_keeps_as_many_runs_as_chosen(tmp_path):
    """The limit is the one in Settings at the time of the save."""
    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.gui.run_history import store_limits

    assert store_limits() == (20, 2 * 1024 ** 3)  # [-], [byte]
    p.set_value(p.KEEP_RUNS, 100)
    p.set_value(p.KEEP_GB, 10)
    assert store_limits() == (100, 10 * 1024 ** 3)


# -- plots ----------------------------------------------------------------------------------------

def _result():
    import numpy as np

    from spacemissionstudio.engine.results import ResultSet, TimeSeries

    result = ResultSet(scenario_name="demo")
    time_s = np.arange(50, dtype=float)
    result.add(TimeSeries("sat-1.altitude", time_s, ("altitude",), (5e5 + time_s).reshape(-1, 1), units="m"))
    return result


def test_the_time_axis_chosen_is_the_one_the_plots_start_with(window):
    """At once for the open plots, and for those of the next start."""
    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.gui.results_widget import ResultsWidget

    combo = _page(window, "plots").preference_controls[p.TIME_AXIS]
    combo.setCurrentIndex(combo.findData("epoch"))
    assert window.results_widget.x_axis_combo.currentData() == "epoch"
    fresh = ResultsWidget()
    assert fresh.x_axis_combo.currentData() == "epoch"
    fresh.deleteLater()


def test_an_exported_plot_is_light_and_of_the_size_chosen(qtbot, qapp, tmp_path, monkeypatch):
    """From the dark theme: a light page of 2400 x 1500 px, and the plot on
    the screen, its theme and its figure stay dark."""
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.gui.results_widget import ResultsWidget
    from spacemissionstudio.gui.theme import TOKENS, state

    mode = state.current()
    state.select("dark")
    try:
        plots = ResultsWidget()
        qtbot.addWidget(plots)
        plots.resize(900, 600)  # [px]
        plots.show()
        with qtbot.waitSignal(plots.plot_drawn, timeout=20000):
            plots.set_result(_result())
        shown, colours = plots.figure, dict(TOKENS)
        pictures = {}
        for name, colour, size in (("dark", "shown", "standard"), ("light", "light", "large")):
            p.set_value(p.PLOT_COLOURS, colour)
            p.set_value(p.PLOT_SIZE, size)
            path = tmp_path / f"{name}.png"
            monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, path=path, **_kw: (str(path), ""))
            plots.save_png_button.trigger()
            qtbot.waitUntil(path.exists, timeout=20000)
            qtbot.waitUntil(lambda: plots._png_poll_state is None, timeout=5000)
            pictures[name] = QImage(str(path))
        sizes = {name: (image.width(), image.height()) for name, image in pictures.items()}
        assert sizes == {"dark": (1400, 900), "light": (2400, 1500)}
        assert pictures["dark"].pixelColor(4, 4).alpha() == 0  # as on the screen: no page behind it
        assert pictures["light"].pixelColor(4, 4).name() == "#ffffff"
        darkest = {name: min(image.pixelColor(x, y).lightness() for y in range(0, 120, 2)
                             for x in range(0, image.width(), 2) if image.pixelColor(x, y).alpha() > 250)
                   for name, image in pictures.items()}  # of the title
        assert darkest["light"] < 80 < 120 < darkest["dark"]
        assert plots.figure is shown and dict(TOKENS) == colours and state.current() == "dark"
    finally:
        state.select(mode)


# -- the user's own shortcuts ------------------------------------------------------------------------

def _give(page, command, keys):
    from PySide6.QtGui import QKeySequence

    page.command_edit.setText(command)
    page.keys_edit.setKeySequence(QKeySequence(keys))
    page.set_shortcut_button.click()


def test_an_own_shortcut_runs_its_command_beside_the_apps_own(window, qtbot):
    """F9 saves as well as Ctrl+S, now and after the next start; Remove
    takes it away."""
    from PySide6.QtGui import QKeySequence

    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.gui.main_window import MainWindow

    page = _page(window, "keyboard")
    _give(page, "File › Save", "F9")
    action = window.commands.action("file.save")
    assert [QKeySequence(keys) in action.shortcuts() for keys in ("Ctrl+S", "F9")] == [True, True]
    assert "F9 now runs File › Save" in page.shortcut_note.text()
    assert ("File", "Save", "Ctrl+S, F9") in window.commands.shortcut_rows()
    assert window.commands["file.save"].keys == "Ctrl+S"  # the menus and the manual name this one
    again = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(again)
    assert QKeySequence("F9") in again.commands.action("file.save").shortcuts()
    page.remove_shortcut_button.click()
    assert QKeySequence("F9") not in action.shortcuts() and QKeySequence("Ctrl+S") in action.shortcuts()
    assert p.shortcuts() == {}


@pytest.mark.parametrize("keys, says", [
    ("Ctrl+S", "already runs File › Save"), ("S", "while you type"), ("Shift+S", "while you type"),
    ("Ctrl+V", "edits text"), ("Ctrl+F", "one of the views"), ("", "Press the keys first")])
def test_keys_with_a_use_already_are_refused_and_the_use_is_named(window, keys, says):
    """The command keeps its keys, and the note says what the keys do now."""
    from spacemissionstudio.gui import preferences as p

    page = _page(window, "keyboard")
    _give(page, "Run › Run", keys)
    assert page.shortcut_note.text().startswith("Not set") and says in page.shortcut_note.text()
    assert p.shortcuts() == {} and window.commands["run.run"].own == ""


def test_the_apps_shortcut_wins_over_an_own_one_for_the_same_keys(qtbot):
    """A later version, or a file from another computer, can give a user's
    keys to a command of the app: two commands on one key would run none."""
    from PySide6.QtGui import QKeySequence
    from PySide6.QtWidgets import QWidget

    from spacemissionstudio.gui.actions import ActionRegistry

    owner = QWidget()
    qtbot.addWidget(owner)
    registry = ActionRegistry(owner)
    registry.set_own_keys({"a": "F7", "b": "F8"})
    registry.add("a", "A", category="File", area="global")
    assert registry["a"].own == "F7" and registry["a"].keys == "F7"
    registry.add("b", "B", category="File", area="global", shortcut="F7")
    assert registry["a"].own == "" and registry["a"].action.shortcuts() == []
    assert registry["b"].action.shortcuts() == [QKeySequence("F7"), QKeySequence("F8")]
    registry.set_own_keys({"a": "F8"})  # a key can move from one command to another
    assert registry["a"].own == "F8" and registry["b"].all_keys == "F7"


# -- back up and reset ---------------------------------------------------------------------------------

def test_reset_asks_first_and_puts_the_page_and_the_window_back(window, monkeypatch):
    """Cancel changes nothing. Reset sets each default in the page and the window."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import preferences as p

    page = _page(window, "runs")
    runs, axis = page.preference_controls[p.KEEP_RUNS], page.preference_controls[p.TIME_AXIS]
    runs.setCurrentIndex(runs.findData(200))
    axis.setCurrentIndex(axis.findData("orbit"))
    _give(page, "Run › Run", "F7")
    assert window.commands["run.run"].own == "F7"
    answers = [QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Reset]
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *_args: answers.pop(0)))
    page.reset_preferences_button.click()
    assert runs.currentData() == 200  # Cancel
    page.reset_preferences_button.click()
    assert runs.currentData() == 20 and p.value(p.KEEP_RUNS) == 20
    assert axis.currentData() == "elapsed" and window.results_widget.x_axis_combo.currentData() == "elapsed"
    assert window.commands["run.run"].own == "" and "default" in page.backup_note.text()


def test_loading_a_file_applies_it_to_the_open_window(window, tmp_path, monkeypatch):
    """The theme, the time axis and a shortcut at once; a shortcut that the
    app uses itself is named, not taken."""
    from PySide6.QtWidgets import QApplication, QFileDialog

    from spacemissionstudio.gui import preferences as p
    from spacemissionstudio.gui.theme import apply_theme, current_theme

    path = tmp_path / "team.json"
    path.write_text(json.dumps({"format": p.FILE_FORMAT, "version": 1, "preferences": {
        "appearance/theme": "dark", p.TIME_AXIS: "orbit"}, "shortcuts": {"run.run": "F7", "file.open": "Ctrl+S"}}),
        encoding="utf-8")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *_a, **_kw: (str(path), "")))
    before, sheet = current_theme(), QApplication.instance().styleSheet()
    page = _page(window, "backup")
    try:
        page.load_preferences_button.click()
        assert current_theme() == "dark" and window.results_widget.x_axis_combo.currentData() == "orbit"
        assert window.commands["run.run"].own == "F7" and window.commands["file.open"].own == ""
        assert "Left out" in page.backup_note.text() and "Open..." in page.backup_note.text()
    finally:
        apply_theme(QApplication.instance(), before)
        if not sheet:
            from spacemissionstudio.gui.theme import set_app_style_sheet

            set_app_style_sheet(QApplication.instance(), "")
