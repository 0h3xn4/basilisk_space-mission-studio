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
"""Home (UI overhaul plan §7, M3): a card per template with its mission
type, orbit and one line read from the template file; the recent
scenarios; New blank scenario; Customize; the reference-data card that
replaced the start-up dialog. ``tests/conftest.py`` points the home folder
(and with it ``settings.ini``) at the test's own folder."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


@pytest.fixture
def home(qtbot):
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    return widget


@pytest.fixture
def window(qtbot):
    """A main window without the start-up question; closing it discards changes."""
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window._confirm_discard_unsaved = lambda: True
    yield window
    window._mark_clean()


def _scenario_file(tmp_path, name: str) -> Path:
    """A copy of template 01 at ``tmp_path / name``: a scenario of the user's own."""
    path = tmp_path / name
    path.write_text((_TEMPLATES / "01_two_body_circular_orbit.json").read_text(encoding="utf-8"), encoding="utf-8")
    return path


# -- the cards: what they say comes from the template files ------------------------

def test_every_template_has_a_card_with_its_type_orbit_and_first_sentence(home):
    """31 cards, in file order; each card's three lines are read from its
    template: the attitude mode, the central body and orbit, the first
    sentence of the description. Nothing else is shown."""
    from spacemissionstudio.gui.load_scenario_widget import first_sentence
    from spacemissionstudio.schema import load_scenario

    files = sorted(_TEMPLATES.glob("*.json"))
    assert len(files) == 51
    assert [card.path for card in home.cards] == files
    for card, path in zip(home.cards, files):
        scenario = load_scenario(path)
        assert card.title_label.text() == scenario.name
        mode = "Orbit only" if scenario.simulation_mode == "orbit_only" else "Full attitude"
        assert card.type_label.text().startswith(mode)
        assert card.type_label.text().endswith(f"{len(scenario.spacecraft)} spacecraft")
        body = scenario.gravity.central_body.replace(" barycenter", "").title()
        assert card.orbit_label.text().startswith(body)
        line = card.line_label.text()
        assert line == first_sentence(scenario.description)
        assert scenario.description.replace("\n", " ").startswith(line[:40]) and 20 < len(line) < 260
        assert line.endswith((".", "!", "?"))


@pytest.mark.parametrize("prefix, mission_type, orbit", [
    ("01", "Orbit only · 1 spacecraft", "Earth · 400 km circular · i 97.0°"),
    ("02", "Orbit only · 1 spacecraft", "Earth · 941 × 35095 km · i 28.5°"),
    ("03", "Orbit only · 1 spacecraft", "Earth · 35788 km circular · i 0.2°"),
    ("04", "Orbit only · 6 spacecraft", "Earth · 700 km circular · i 53.0°"),
    ("07", "Full attitude · Sun pointing · 1 spacecraft", "Earth · 550 km circular · i 97.6° · Sun-synchronous"),
    ("19", "Full attitude · 1 spacecraft", "Earth · 550 km circular · i 97.6° · Sun-synchronous"),
    ("30", "Orbit only · 1 spacecraft", "Mars · 11004 × 18204 km · i 30.0°"),
    ("31", "Orbit only · 1 spacecraft", "Eros · 35 km from the centre · i 90.0°"),
])
def test_a_cards_type_and_orbit(home, prefix, mission_type, orbit):
    """Examples: a circular LEO, an eccentric orbit as periapsis and
    apoapsis altitudes, GEO, a constellation, a Sun-synchronous orbit with
    its pointing mode (template 19 points by its comms link, not an
    attitude mode, so none is named), Mars (its radius) and Eros (no single
    radius: from the centre)."""
    card = next(card for card in home.cards if card.name.startswith(prefix))
    assert card.type_label.text() == mission_type
    assert card.orbit_label.text() == orbit


def test_the_first_sentence_ends_at_a_full_stop_followed_by_a_space():
    """A sentence ends at ". " even before a lower-case word (template 29's
    "Sun-synchronous. follower-1"), not inside "e = 0.7" or after "e.g."."""
    from spacemissionstudio.gui.load_scenario_widget import first_sentence

    assert first_sentence("At 550 km, Sun-synchronous. follower-1 starts behind.") == "At 550 km, Sun-synchronous."
    assert first_sentence("An orbit (e = 0.7), with drag, e.g. a GTO. More.") == "An orbit (e = 0.7), with drag, e.g. a GTO."
    assert first_sentence("One line\nwrapped. Next.\n\nWhat to look at:\n- x") == "One line wrapped."
    assert first_sentence("") == ""


def test_the_filter_narrows_the_cards_and_says_how_many(home, qtbot):
    """Typing narrows the cards to those whose text has every word; the
    count says "n of 31"; no match shows the empty state."""
    home.show()
    home.filter_edit.setText("monte carlo")
    shown = home.grid.visible_cards()
    assert {card.name[:2] for card in shown} == {"09", "25", "34", "37", "44", "48"}
    assert home.templates_count.text() == "6 of 51"
    home.filter_edit.setText("no such template anywhere")
    assert home.grid.visible_cards() == [] and home.grid.empty_label.isVisible()
    home.filter_edit.clear()
    assert len(home.grid.visible_cards()) == 51 and home.templates_count.text() == "51"


def test_the_cards_fill_the_width_in_columns(app_look, home, qtbot):
    """As many columns as the width holds, never a card narrower than its
    least width; the cards follow a resize."""
    from spacemissionstudio.gui.load_scenario_widget import CARD_MIN_WIDTH_PX

    home.resize(1800, 900)  # [px]
    home.show()
    qtbot.waitUntil(lambda: home.grid.columns() >= 3)
    wide = home.grid.columns()
    assert all(card.width() >= CARD_MIN_WIDTH_PX for card in home.cards)
    home.resize(900, 900)  # [px]
    qtbot.waitUntil(lambda: home.grid.columns() < wide)
    assert all(card.width() >= CARD_MIN_WIDTH_PX for card in home.cards)


def test_the_keyboard_reaches_the_cards_once_and_moves_with_the_arrows(home, qtbot):
    """One Tab stop for all the cards; Right and Down move the selection
    (Down by a row), Home and End to the ends; Enter opens the card."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    home.resize(1800, 900)  # [px]
    with qtbot.waitActive(home):
        home.show()
        home.activateWindow()
    qtbot.waitUntil(lambda: home.grid.columns() >= 3)
    cards = home.grid.cards  # in the order shown (catalog order); home.cards is in file order
    tab_stops = [card for card in cards if card.focusPolicy() & Qt.FocusPolicy.TabFocus]
    assert tab_stops == [cards[0]]
    cards[0].setFocus()
    qtbot.waitUntil(lambda: home.selected_card() is cards[0])  # a card selects itself on taking the focus
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Right)
    assert home.selected_card() is cards[1] and QApplication.focusWidget() is cards[1]
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Down)
    assert home.selected_card() is _card_below(home, cards[1])
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_End)
    assert home.selected_card() is cards[-1]
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Home)
    assert home.selected_card() is cards[0]
    assert [card for card in cards if card.focusPolicy() & Qt.FocusPolicy.TabFocus] == [cards[0]]
    opened = []
    home.path_chosen.connect(opened.append)
    qtbot.keyClick(QApplication.focusWidget(), Qt.Key.Key_Return)
    assert opened == [cards[0].path]


def _card_below(home, card):
    """The card one row below ``card`` on the screen: in the next row of
    cards (the cards are in groups under headings, so not ``index +
    columns``), in its column, or that row's last card when it is shorter."""
    def top_left(other):
        return other.mapTo(home, other.rect().topLeft())

    here = top_left(card)
    below = [other for other in home.grid.visible_cards() if top_left(other).y() > here.y()]
    row_y = min(top_left(other).y() for other in below)
    row = sorted((other for other in below if top_left(other).y() == row_y), key=lambda other: top_left(other).x())
    return [other for other in row if top_left(other).x() <= here.x()][-1]


def test_a_cards_open_button_opens_that_template(home, qtbot):
    """A card's double-click (its Open, UI audit B12) hands on its own file,
    whatever is selected."""
    from PySide6.QtCore import Qt

    home.select(0)
    opened = []
    home.path_chosen.connect(opened.append)
    qtbot.mouseDClick(home.cards[4], Qt.MouseButton.LeftButton)
    assert opened == [home.cards[4].path]


def test_the_details_customize_opens_the_wizard_for_the_selected_template(home, monkeypatch):
    """Customize... in the details runs the wizard of the selected card's
    template and hands on its result."""
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    assert not home.customize_template_button.isEnabled()
    seen = []

    def accept(wizard):
        seen.append(wizard)
        return TemplateCustomizeWizard.DialogCode.Accepted

    monkeypatch.setattr(TemplateCustomizeWizard, "exec", accept)
    emitted = []
    home.scenario_customized.connect(emitted.append)
    home.select("18 - LEO station-keeping")
    assert home.customize_template_button.isEnabled()
    home.customize_template_button.click()
    assert len(seen) == 1 and [s.name for s in emitted] == ["18 - LEO station-keeping"]


def test_customize_opens_the_wizard_from_the_window(window, monkeypatch):
    """In the window, Customize and open... of the card selected opens the
    wizard, and its result opens in the Scenario area without a file (Save
    As writes one)."""
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    monkeypatch.setattr(TemplateCustomizeWizard, "exec", lambda self: TemplateCustomizeWizard.DialogCode.Accepted)
    home = window.load_scenario_widget
    home.select("22 - Starter: your first LEO satellite")
    home.customize_template_button.click()
    assert window.current_view() is window.scenario_editor
    assert window._current_path is None
    assert window.scenario_editor.to_scenario().name == "22 - Starter: your first LEO satellite"


def test_a_selected_card_is_marked_and_the_details_follow(home):
    """One card is selected at a time; the details show its title, its two
    summary lines and the whole description."""
    first = home.select(0)
    second = home.select(5)
    assert second.is_selected() and not first.is_selected()
    assert home.description_title.text() == second.name
    assert home.description_meta.text() == f"{second.type_label.text()}\n{second.orbit_label.text()}"
    assert "What to look at" in [fold.button.text() for fold in home.folds]  # folded under the gist
    assert not any(fold.is_open() for fold in home.folds)
    assert not home.details_empty.isVisible()



def test_no_card_shows_a_double_hyphen_as_a_dash(home):
    """Some template descriptions write a dash as "--" ("another snapshot
    -- instead of"); the window writes a dash as "–" (UI audit B4, UI-34).
    A card's line, its accessible description and the details of every
    card show "–"; the template files keep their text, and a name such as
    "bus--avionics" or a flag such as "--out" keeps its hyphens."""
    import re

    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui.load_scenario_widget import first_sentence, shown_dashes
    from spacemissionstudio.schema import load_scenario

    dash = re.compile(r"(?<!\S)--(?!\S)")
    with_dashes = [card for card in home.cards if dash.search(load_scenario(card.path).description)]
    assert len(with_dashes) >= 5
    for index, card in enumerate(home.cards):
        home.select(index)
        shown = [card.line_label.text(), card.accessibleDescription(), home.description_label.text(),
                 *(fold.button.text() for fold in home.folds),
                 *(label.text() for fold in home.folds for label in fold.findChildren(QLabel))]
        assert [text for text in shown if dash.search(text)] == [], card.name
    sequence = next(card for card in home.cards if card.name.startswith("08"))
    home.select(home.cards.index(sequence))
    assert "another snapshot – instead of" in first_sentence(sequence.description)
    assert "another snapshot – instead of" in sequence.line_label.text()
    assert "-- instead of" in load_scenario(sequence.path).description  # the file is as it was
    assert shown_dashes("bus--avionics, --out, a -- b\n-- c") == "bus--avionics, --out, a – b\n– c"


# -- recent scenarios -----------------------------------------------------------------

def test_recent_scenarios_start_empty_with_open_beside_them(home, qtbot):
    """No recent scenario: the empty state says what will be listed, with
    Open a scenario file... under it."""
    home.show()
    assert home.recent_list.count() == 0
    assert home.recent_empty.isVisible() and not home.recent_list.isVisible()
    assert home.browse_button.isVisible()
    assert not home.clear_recent_button.isVisible()


def test_opening_and_saving_a_file_lists_it_first(window, tmp_path, monkeypatch):
    """A scenario opened or saved goes to the top of the list, once."""
    from PySide6.QtWidgets import QFileDialog

    first, second = _scenario_file(tmp_path, "first.json"), _scenario_file(tmp_path, "second.json")
    home = window.load_scenario_widget
    assert window.open_path(first)
    assert window.open_path(second)
    assert home.recent_paths() == [second.resolve(), first.resolve()]
    saved = tmp_path / "saved.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(saved), "")))
    window.on_save_as()
    assert home.recent_paths() == [saved.resolve(), second.resolve(), first.resolve()]
    assert window.open_path(first)
    assert home.recent_paths() == [first.resolve(), saved.resolve(), second.resolve()]


def test_a_template_opened_is_not_a_recent_scenario(window):
    """The built-in templates are on the cards; opening one does not add it."""
    assert window.open_path(_TEMPLATES / "01_two_body_circular_orbit.json")
    assert window.load_scenario_widget.recent_paths() == []


def test_the_list_keeps_the_last_ten(tmp_path):
    """Eleven files opened: the oldest drops off. Kept in settings.ini."""
    from spacemissionstudio.gui import recent_files

    paths = [_scenario_file(tmp_path, f"s{index:02d}.json") for index in range(11)]
    for path in paths:
        recent_files.remember(path)
    assert recent_files.MAX_RECENT == 10
    assert recent_files.recent() == [path.resolve() for path in reversed(paths[1:])]
    assert (Path.home() / ".spacemissionstudio" / "settings.ini").is_file()
    recent_files.remember(paths[5])
    assert recent_files.recent()[0] == paths[5].resolve() and len(recent_files.recent()) == 10
    recent_files.clear()
    assert recent_files.recent() == []


def test_a_single_recent_file_reads_back_as_a_list(tmp_path):
    """An INI list of one entry reads back as a string; it is still one path."""
    from spacemissionstudio.gui import recent_files

    path = _scenario_file(tmp_path, "only.json")
    recent_files.remember(path)
    assert recent_files.recent() == [path.resolve()]


def test_a_missing_file_is_marked_and_not_opened(home, tmp_path, qtbot, reported):
    """A recent file that is gone says "(missing)" with a warning icon; Enter
    on it opens nothing and says why."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui import recent_files

    present, gone = _scenario_file(tmp_path, "present.json"), _scenario_file(tmp_path, "gone.json")
    recent_files.remember(present)
    recent_files.remember(gone)
    gone.unlink()
    home.refresh_recent()
    texts = [home.recent_list.item(row).text().split("\n")[0] for row in range(home.recent_list.count())]
    assert texts == ["gone.json (missing)", "present.json"]
    assert home.recent_list.item(0).data(Qt.ItemDataRole.UserRole + 1) is True
    assert not home.recent_list.item(0).icon().isNull()
    assert "moved or deleted" in home.recent_list.item(0).toolTip()
    opened = []
    home.path_chosen.connect(opened.append)
    home.recent_list.itemActivated.emit(home.recent_list.item(0))
    assert opened == []
    assert reported and reported[-1][1] == "warning" and "missing" in reported[-1][0]
    home.recent_list.itemActivated.emit(home.recent_list.item(1))
    assert opened == [present.resolve()]


def test_recent_scenarios_name_their_folder_and_last_save(home, tmp_path):
    """Audit UX-17: two studies' scenario.json do not look the same; each
    recent entry names its folder and when it was last saved."""
    import os
    from datetime import datetime

    from spacemissionstudio.gui import recent_files

    for folder in ("study_a", "study_b"):
        (tmp_path / folder).mkdir()
    first = _scenario_file(tmp_path / "study_a", "scenario.json")
    second = _scenario_file(tmp_path / "study_b", "scenario.json")
    stamp = datetime(2026, 12, 1, 9, 30).timestamp()
    os.utime(first, (stamp, stamp))
    recent_files.remember(first)
    recent_files.remember(second)
    home.refresh_recent()
    texts = [home.recent_list.item(row).text() for row in range(home.recent_list.count())]
    assert texts[0] != texts[1]
    assert texts[1].split("\n") == ["scenario.json", f"{recent_files.folder_text(first.resolve())} · saved 01 Dec 2026 09:30"]
    assert "study_b" in texts[0].split("\n")[1] and "saved" in texts[0]


def test_delete_takes_a_scenario_off_the_list_and_clear_empties_it(home, tmp_path, qtbot):
    """Delete forgets the current entry (the file stays); Clear empties the
    list and shows the empty state."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui import recent_files

    paths = [_scenario_file(tmp_path, f"{name}.json") for name in ("a", "b", "c")]
    for path in paths:
        recent_files.remember(path)
    home.show()
    home.refresh_recent()
    home.recent_list.setCurrentRow(1)
    qtbot.keyClick(home.recent_list, Qt.Key.Key_Delete)
    assert home.recent_paths() == [paths[2].resolve(), paths[0].resolve()]
    assert all(path.is_file() for path in paths)
    home.clear_recent_button.click()
    assert home.recent_paths() == [] and recent_files.recent() == []
    assert home.recent_empty.isVisible()


def test_a_recent_scenario_opens_in_the_window(window, tmp_path):
    """Enter on a recent scenario opens it in the Scenario area."""
    path = _scenario_file(tmp_path, "mine.json")
    assert window.open_path(path)
    window.on_new()
    home = window.load_scenario_widget
    home.recent_list.itemActivated.emit(home.recent_list.item(0))
    assert window._current_path == path.resolve() or window._current_path == path
    assert window.current_view() is window.scenario_editor


# -- the reference-data card ----------------------------------------------------------

def test_the_start_up_question_is_a_card_on_home_not_a_dialog(qtbot):
    """A window that asks at start-up shows the card on Home (any modal
    dialog would fail the test: tests/gui/conftest.py); Not now hides it and
    fetches nothing."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui import startup_fetch_dialog
    from spacemissionstudio.gui.main_window import MainWindow

    from spacemissionstudio.engine import reference_data

    started = []
    real_start = startup_fetch_dialog.StartupFetchWorker.start
    real_needs = reference_data.needs_attention
    startup_fetch_dialog.StartupFetchWorker.start = lambda self: started.append(self)
    reference_data.needs_attention = lambda _item: True  # a file a run needs is missing: it asks (HOME-4)
    try:
        window = MainWindow(prompt_startup_fetch=True, check_autosave_recovery=False)
        qtbot.addWidget(window)
        window.show()
        card = window.load_scenario_widget.reference_card
        qtbot.waitUntil(card.isVisible, timeout=60000)  # [ms] after the files are read (HOME-4)
        assert window.shell.current_area() == "home"
        assert len(card.checkboxes) == 3 and card.fetch_button.isEnabled()
        card.skip_button.click()
        QApplication.processEvents()
        assert not card.isVisible() and started == []
    finally:
        startup_fetch_dialog.StartupFetchWorker.start = real_start
        reference_data.needs_attention = real_needs


def test_the_card_offers_what_the_dialog_offered(home):
    """The card's items and defaults are the dialog's (one function makes both)."""
    from spacemissionstudio.gui.startup_fetch_dialog import StartupFetchDialog

    home.reference_card.ask()
    dialog = StartupFetchDialog()
    try:
        card_items = [(box.text(), box.isChecked()) for box in home.reference_card.checkboxes]
        dialog_items = [(box.text(), box.isChecked()) for box in (
            dialog.kernels_checkbox, dialog.space_weather_checkbox, dialog.earth_orientation_checkbox)]
        assert card_items == dialog_items
    finally:
        dialog.deleteLater()


def test_fetch_now_runs_in_a_worker_and_reports_the_summary(home, qtbot, monkeypatch):
    """Fetch now starts the worker with the ticked items, shows that it runs
    (its controls disabled) and, when done, reports one line per item as a
    toast. A failure comes first, in the toast's line too, and the card
    stays with the failure listed, Try again and Dismiss (audit 2026-12
    UX-07: before, the toast said only the support data's success)."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    shown = []
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))
    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_kernels", staticmethod(lambda: (True, "2/2 available.")))
    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_space_weather",
                        staticmethod(lambda: (False, "no network")))
    home.show()
    card = home.reference_card
    card.ask()
    card.checkboxes[2].setChecked(False)  # not the Earth orientation files
    assert card.selected() == (True, True, False)
    with qtbot.waitSignal(card.fetched, timeout=10000):
        card.fetch_button.click()
        assert not card.fetch_button.isEnabled() and card.progress.isVisible() and card.cancel_button.isVisible()
    assert not card.is_running()
    assert len(shown) == 1
    kind, text = shown[0]
    assert kind == "warning"
    assert text.splitlines()[0] == "Reference data: Space weather: could not fetch (no network)"
    assert "Support data: 2/2 available." in text and "Earth orientation" not in text
    assert card.isVisible() and card.result_label.isVisible()
    assert "Space weather: could not fetch (no network)" in card.result_label.text()
    assert "Support data" not in card.result_label.text()  # only the failures stay
    assert (card.fetch_button.text(), card.skip_button.text()) == ("Try again", "Dismiss")
    assert card.fetch_button.isEnabled() and not card.cancel_button.isVisible()
    with qtbot.waitSignal(card.finished, timeout=1000):
        card.skip_button.click()
    assert not card.isVisible()


def test_a_fetch_without_failures_hides_the_card(home, qtbot, monkeypatch):
    """Every item fetched: a success toast, and the card goes."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    shown = []
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))
    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_kernels", staticmethod(lambda: (True, "2/2 available.")))
    home.show()
    card = home.reference_card
    card.ask()
    for box in card.checkboxes[1:]:
        box.setChecked(False)
    with qtbot.waitSignal(card.finished, timeout=10000):
        card.fetch_button.click()
    assert not card.isVisible() and shown == [("success", "Reference data: Support data: 2/2 available.")]


def test_cancel_starts_no_further_item(home, qtbot, monkeypatch):
    """Cancel while the first item runs: it ends, the next item does not
    start, and the summary says which items were not fetched (UX-07)."""
    import threading

    from spacemissionstudio.gui import startup_fetch_dialog as module

    release = threading.Event()
    started = []

    def slow_kernels():
        started.append("kernels")
        release.wait(10)
        return True, "2/2 available."

    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_kernels", staticmethod(slow_kernels))
    monkeypatch.setattr(module.StartupFetchWorker, "_fetch_space_weather",
                        staticmethod(lambda: pytest.fail("cancelled before it started")))
    shown = []
    monkeypatch.setattr(module, "report", lambda parent, text, kind="error": shown.append((kind, text)))
    home.show()
    card = home.reference_card
    card.ask()
    card.checkboxes[2].setChecked(False)
    card.fetch_button.click()
    qtbot.waitUntil(lambda: started == ["kernels"])
    card.cancel_button.click()
    assert not card.cancel_button.isEnabled() and "Cancelling" in card.progress_label.text()
    with qtbot.waitSignal(card.fetched, timeout=10000):
        release.set()
    kind, text = shown[0]
    assert kind == "warning" and text.splitlines()[0] == "Reference data: Cancelled: Space weather not fetched"
    assert "Support data: 2/2 available." in text


def test_fetch_now_with_nothing_ticked_fetches_nothing(home, monkeypatch):
    """Every item unticked: Fetch now only hides the card."""
    from spacemissionstudio.gui import startup_fetch_dialog as module

    monkeypatch.setattr(module.StartupFetchWorker, "start", lambda self: pytest.fail("nothing was ticked"))
    card = home.reference_card
    card.ask()
    for box in card.checkboxes:
        box.setChecked(False)
    card.fetch_button.click()
    assert not card.isVisible() and not card.is_running()


# -- the page in the window -------------------------------------------------------------

def test_new_blank_scenario_and_open_are_on_home(window, monkeypatch):
    """New blank scenario makes the blank scenario; Open a scenario file...
    opens the picked file."""
    from PySide6.QtWidgets import QFileDialog

    home = window.load_scenario_widget
    home.start_from_scratch.button.click()
    assert window.current_view() is window.scenario_editor and window._current_path is None
    picked = _TEMPLATES / "18_leo_station_keeping.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(picked), "")))
    home.browse_button.click()
    assert window._current_path == picked


def test_the_reference_data_card_takes_only_the_height_it_needs(app_look, home, qtbot):
    """Above the columns, the card is as tall as its contents; the columns
    take the rest of the page (the harness found the card stretched)."""
    from PySide6.QtWidgets import QApplication

    home.resize(1400, 1000)  # [px]
    home.show()
    home.reference_card.ask()
    QApplication.processEvents()
    card = home.reference_card
    qtbot.waitUntil(lambda: card.height() > 0)
    assert card.height() <= card.sizeHint().height() + 1  # [px]
    assert home.splitter.height() > home.height() - card.height() - 40  # [px] the band's margin and spacing


def test_the_card_text_follows_a_live_theme_switch(home, restored_theme):
    """The cards paint their text themselves; after a switch to dark it is
    drawn in the dark theme's colours (CLAUDE.md, "Live theme switch").
    Anti-aliasing blends thin strokes with the background (on CI no pixel of
    13 px regular text was the token itself), so the text's ink is the pixel
    farthest from the background, and it must be nearer this theme's token
    than the other theme's."""
    from collections import Counter

    from PySide6.QtGui import QColor

    from spacemissionstudio.gui.theme import apply_theme, tokens

    def distance(a, b):
        return sum((x - y) ** 2 for x, y in zip(a, b))

    def ink(widget):
        image = widget.grab().toImage()
        pixels = [image.pixelColor(x, y).getRgb()[:3] for y in range(image.height()) for x in range(image.width())]
        background = Counter(pixels).most_common(1)[0][0]
        return max(pixels, key=lambda pixel: distance(pixel, background))

    def rgb(mode, token):
        return QColor(tokens.tokens(mode)[token]).getRgb()[:3]

    home.resize(1400, 900)  # [px]
    home.show()
    card = home.cards[0]
    for mode, other in (("light", "dark"), ("dark", "light")):
        apply_theme(restored_theme, mode)
        for widget, token in ((card.title_label, "text.primary"), (card.type_label, "text.secondary")):
            seen = ink(widget)
            assert distance(seen, rgb(mode, token)) < distance(seen, rgb(other, token)), (mode, token, seen)


def test_the_status_bar_follows_a_reference_data_fetch(window, qtbot):
    """While Home's card fetches, the status bar's data entry says so and
    shows; when it ends, the files are read again and the entry says their
    state, not the one from before the fetch (audit 2026-12 UX-07)."""
    card = window.load_scenario_widget.reference_card
    panel = window.data_panel_widget
    items = window.status_items
    items.set_details(False)
    qtbot.waitUntil(lambda: panel._reader is None or not panel._reader.isRunning(), timeout=60000)
    card.fetch_started.emit()
    assert items.data_button.text() == "Reference data: fetching..." and items.data_button.isVisibleTo(window)
    before = panel._reader
    with qtbot.waitSignal(panel.refreshed, timeout=60000):
        card.fetched.emit()
        assert panel._reader is not before  # read again
    assert items.data_button.text().startswith("Reference data: ") and "fetching" not in items.data_button.text()
