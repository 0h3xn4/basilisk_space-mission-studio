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
"""Home's Start column after the home screen review (2026-12, decisions
HOME-1 to HOME-7): Continue or Start here as the one primary action,
pinned and filtered recent scenarios that open with one click, Alt+1 to
Alt+9, Learn with Hide, the At start choice, the recovered work as a card
and the reference-data question only when something needs it.
``tests/conftest.py`` points the home folder (and ``settings.ini``) at the
test's own folder."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _scenario_file(folder: Path, name: str, template: str = "01_two_body_circular_orbit.json") -> Path:
    path = folder / name
    path.write_text((_TEMPLATES / template).read_text(encoding="utf-8"), encoding="utf-8")
    return path


@pytest.fixture
def home(qtbot):
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.resize(1400, 900)  # [px]
    return widget


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    w.resize(1400, 850)  # [px]
    yield w
    w._mark_clean()


# -- the recent list's rules: pins, Clear, last ----------------------------------------------------------------------

def test_a_pinned_scenario_stays_on_top_and_never_drops_off(tmp_path):
    """A pinned file is listed first and stays when ten newer files push the others out."""
    from spacemissionstudio.gui import recent_files

    paths = [_scenario_file(tmp_path, f"s{index:02d}.json") for index in range(12)]
    recent_files.remember(paths[0])
    recent_files.set_pinned(paths[0], True)
    for path in paths[1:]:
        recent_files.remember(path)
    listed = recent_files.recent()
    assert listed[0] == paths[0].resolve() and recent_files.is_pinned(paths[0])
    assert len(listed) == 1 + recent_files.MAX_RECENT  # the pinned one does not count
    recent_files.clear()
    assert recent_files.recent() == [paths[0].resolve()]  # Clear keeps the pinned ones
    recent_files.set_pinned(paths[0], False)
    assert recent_files.pinned() == [] and recent_files.recent() == [paths[0].resolve()]
    recent_files.forget(paths[0])
    assert recent_files.recent() == []


def test_continue_is_the_file_opened_or_saved_last_even_when_another_is_pinned(tmp_path):
    """Continue offers the file used last, not the pinned one, and skips a file that is gone."""
    from spacemissionstudio.gui import recent_files

    first, second = _scenario_file(tmp_path, "first.json"), _scenario_file(tmp_path, "second.json")
    assert recent_files.last() is None
    recent_files.remember(first)
    recent_files.remember(second)
    recent_files.set_pinned(first, True)
    assert recent_files.recent()[0] == first.resolve() and recent_files.last() == second.resolve()
    second.unlink()  # gone: the next one that is there
    assert recent_files.last() == first.resolve()


# -- the Start column -------------------------------------------------------------------------------------------------

def test_first_start_shows_start_here_with_the_starter_and_one_instruction(home, qtbot):
    """No recent scenario (rule 6): Start here names the starter template,
    its button is the accent and opens it; one line says what to do next."""
    home.show()
    card = home.start_card
    assert card.isVisible() and card.mode == "start"
    assert card.title_label.text() == "Start here" and card.name_label.text().startswith("22 - Starter")
    assert card.hint_label.isVisible() and "Run (Ctrl+R)" in card.hint_label.text()
    assert card.button.property("variant") == "primary"
    assert home.open_template_button.property("variant") == "secondary"
    opened = []
    home.path_chosen.connect(opened.append)
    card.button.click()
    assert opened == [_TEMPLATES / "22_starter_first_leo_satellite.json"]


def test_continue_names_the_last_scenario_and_what_it_is(home, qtbot, tmp_path):
    """With recent scenarios (rule 1): Continue shows the last one, its
    folder and last save, and (read a file per turn) what it is."""
    from spacemissionstudio.gui import recent_files

    older = _scenario_file(tmp_path, "older.json")
    last = _scenario_file(tmp_path, "formation.json", "05_formation_flying_phasing.json")
    recent_files.remember(older)
    recent_files.remember(last)
    home.show()
    card = home.start_card
    assert card.mode == "continue" and card.title_label.text() == "Continue"
    assert card.name_label.text() == "formation.json" and "saved" in card.where_label.text()
    qtbot.waitUntil(lambda: "2 spacecraft" in card.summary_label.text())
    item = home.recent_list.item(0)
    qtbot.waitUntil(lambda: "1 spacecraft" in (home.recent_list.item(1).data(home_roles()["summary"]) or ""))
    assert item.text().split("\n")[0] == "formation.json"  # the text stays name, then folder and save
    opened = []
    home.path_chosen.connect(opened.append)
    card.button.click()
    assert opened == [last.resolve()]


def home_roles():
    from spacemissionstudio.gui import home_start

    return {"summary": home_start.SUMMARY_ROLE, "pinned": home_start.PINNED_ROLE}


def test_one_click_opens_a_recent_scenario_and_its_pin_pins_it(home, qtbot, tmp_path):
    """One click on a recent row opens it, and a click on its pin icon pins it instead."""
    from PySide6.QtCore import QPoint, Qt

    from spacemissionstudio.gui import recent_files

    paths = [_scenario_file(tmp_path, f"{name}.json") for name in ("a", "b")]
    for path in paths:
        recent_files.remember(path)
    home.show()
    qtbot.waitExposed(home)
    opened = []
    home.path_chosen.connect(opened.append)
    recent = home.recent_list
    rect = recent.visualItemRect(recent.item(1))
    qtbot.mouseClick(recent.viewport(), Qt.MouseButton.LeftButton, pos=rect.center() - QPoint(rect.width() // 4, 0))
    assert opened == [paths[0].resolve()]  # one click, not two
    pin = home.recent_delegate.pin_rect(rect).center()
    qtbot.mouseClick(recent.viewport(), Qt.MouseButton.LeftButton, pos=pin)
    assert opened == [paths[0].resolve()]  # the pin does not open
    assert recent_files.is_pinned(paths[0]) and home.recent_paths()[0] == paths[0].resolve()
    assert recent.item(0).data(home_roles()["pinned"]) is True


def test_the_filter_and_alt_numbers_open_what_is_shown(home, qtbot, tmp_path):
    """More than three recent scenarios: a filter shows; Alt+1 to Alt+9
    open the ones shown, in order; Ctrl+F goes to the filter."""
    from spacemissionstudio.gui import recent_files

    paths = [_scenario_file(tmp_path, f"{name}.json") for name in ("alpha", "bravo", "charlie", "delta")]
    for path in paths:
        recent_files.remember(path)
    home.show()
    qtbot.waitExposed(home)
    assert home.recent_filter.isVisible()
    home.recent_filter.setText("bravo")
    assert [item.text().split("\n")[0] for item in home.shown_recent_items()] == ["bravo.json"]
    opened = []
    home.path_chosen.connect(opened.append)
    first = home.recent_shortcuts[0]
    assert first.key().toString() == "Alt+1"
    first.activated.emit()
    assert opened == [paths[1].resolve()]
    home.recent_filter.setText("nothing like it")
    assert home.recent_no_match.isVisible() and not home.recent_list.isVisible()
    home.recent_filter.clear()
    home.focus_filter()
    assert home.focusWidget() is home.recent_filter  # the focus once the window is active


def test_learn_hides_and_settings_shows_it_again(window, qtbot):
    """Hide removes the Learn section, and the Settings check box brings it back."""
    from spacemissionstudio.gui import home_settings

    home = window.load_scenario_widget
    window.show()
    window.shell.show_area("home")
    learn = home.learn
    assert learn.isVisible() and not learn.is_open()
    learn.toggle.click()
    assert [button.text() for button in learn.buttons] == [
        "User Manual", "How SpaceMissionStudio Computes", "Keyboard shortcuts", "Command palette"]
    learn.hide_button.click()
    assert not learn.isVisible() and home_settings.learn_hidden()
    assert not window.settings_page.learn_check.isChecked()
    window.settings_page.learn_check.setChecked(True)
    assert not learn.isHidden() and not home_settings.learn_hidden()


# -- the window ----------------------------------------------------------------------------------------------------

def test_ctrl_shift_o_continues_and_at_start_can_reopen_the_last(window, qtbot, tmp_path):
    """Ctrl+Shift+O opens the last scenario, and "At start" can open it when the app starts."""
    from spacemissionstudio.gui import home_settings

    path = _scenario_file(tmp_path, "mine.json")
    assert window.open_path(path)
    window.on_new()
    assert window.commands.action("file.continue").shortcut().toString() == "Ctrl+Shift+O"
    window.commands.action("file.continue").trigger()
    assert Path(window._current_path) == path.resolve()

    window.on_new()
    window.start_up()  # At start: Show Home (the default)
    assert window._current_path is None
    home_settings.set_at_start(home_settings.START_LAST)
    window.start_up()
    assert Path(window._current_path) == path.resolve()


def test_recovered_work_is_a_card_on_home_not_a_box(window, qtbot, monkeypatch):
    """After a crash (rule 5): a card on Home, Restore the accent; this
    session's autosave can write meanwhile, in a file of its own, and
    Discard keeps that one (E2E-19)."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.schema import load_scenario

    asked = []
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: asked.append(a) or 0))
    autosave.write_recovery_file(load_scenario(_TEMPLATES / "01_two_body_circular_orbit.json"), None)
    autosave._own = None  # as if another process had written it, and crashed (this drops its lock)
    window.show()
    window._check_autosave_recovery()
    home = window.load_scenario_widget
    card = home.recovered_card
    assert asked == [] and card.isVisible() and window.shell.current_area() == "home"
    assert card.restore_button.property("variant") == "primary"
    assert home.start_card.button.property("variant") == "secondary"
    assert window.open_path(_TEMPLATES / "18_leo_station_keeping.json")  # other work first
    window._mark_dirty()
    window._autosave_timer.timeout.emit()
    assert autosave.read_recovery_file().scenario.name == window.scenario_editor.name_edit.text()
    crashed = window._recovery_info.file
    assert crashed.exists()  # opening and autosaving other work leaves the crash's file alone
    card.discard_button.click()
    assert not card.isVisible() and not crashed.exists()
    assert autosave.read_recovery_file() is not None  # this session's copy stays


def test_the_reference_data_question_waits_until_something_needs_it(qtbot, monkeypatch):
    """Rule 5: with every file a run needs in place, no card at start."""
    from spacemissionstudio.engine import reference_data
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(reference_data, "needs_attention", lambda _item: False)
    window = MainWindow(prompt_startup_fetch=True, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.show()
    qtbot.waitUntil(lambda: not window._ask_reference_data, timeout=60000)  # [ms] the files were read
    assert not window.load_scenario_widget.reference_card.isVisible()
