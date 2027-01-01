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
"""Tests for gui.load_scenario_widget.LoadScenarioWidget -- exercised
against the REAL bundled templates (spacemissionstudio/scenarios/templates/),
not synthetic fixtures, since the whole point of this widget is
surfacing exactly those files.
"""


import pytest

pytestmark = pytest.mark.requires_gui


def test_populates_one_item_per_bundled_template(qtbot):
    """The Load page lists one row per template file."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR, LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    expected_count = len(list(TEMPLATES_DIR.glob("*.json")))
    assert expected_count >= 9
    assert len(widget.cards) == expected_count


def test_items_are_in_filename_order(qtbot):
    """The rows are in file-name order, starting with template 01."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    # Filenames are zero-padded ("01_...", "02_...", ...), so their
    # scenario "name" fields (which each start with the same number,
    # e.g. "01 - Two-body circular orbit") sort the same way -- this
    # confirms the list wasn't accidentally reordered by e.g. an
    # unsorted glob() or dict iteration.
    titles = [card.name for card in widget.cards]
    assert titles == sorted(titles)
    assert titles[0].startswith("01")


def test_no_selection_disables_open_button_and_clears_description(qtbot):
    """Without a selection, Open is disabled and no description is shown."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    assert not widget.open_template_button.isEnabled()
    assert widget.description_label.text() == ""


def _customize_button(widget, name_substring: str):
    """The template's "Customize and open..." button: its card selected, the
    details' button (UI audit B12: a card has no buttons of its own; the
    details hold Open template and Customize and open... for the card
    selected).
    """
    matches = [card for card in widget.cards if name_substring in card.name]
    assert len(matches) == 1, f"expected exactly one template matching {name_substring!r}, got {matches}"
    widget.select(matches[0].name)
    return widget.customize_template_button


def test_left_pane_content_fits_a_default_window_without_horizontal_scrolling(wide_screen, qtbot, restored_theme):
    """Regression test for a real layout bug found by audit: a second,
    full-width "Customize: <whole template title>..." button per template
    demanded up to ~670 px, forcing the Load Scenario tab into a
    horizontal scrollbar at the default 1400x850 window size (left pane
    ~580 px) -- clipping the intro text mid-word and hiding this tab's own
    buttons behind the scrollbar. Home is the whole area since M2a: it
    fits a 1280 px window with the inspector shown, without widening it.
    """
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.theme import apply_theme

    apply_theme(restored_theme, "light")  # widths measured with the app's fonts, not Qt's default
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.resize(1280, 720)  # [px]
    window.show()
    qtbot.waitExposed(window)
    window.shell.show_area("home")
    assert not window.side_dock.isVisible()  # Home puts the panels aside, so its page has the width
    home = window.load_scenario_widget
    qtbot.waitUntil(lambda: home.grid.columns() > 0)
    assert window.width() == 1280  # [px]
    assert home.width() >= home.minimumSizeHint().width()
    assert all(not area.horizontalScrollBar().isVisible()
               for area in (home.start_scroll, home.grid_scroll, home.description_scroll))


def test_customize_button_exists_for_every_template_with_a_registered_wizard_spec(qtbot):
    """Every bundled template has a registered spec now (see
    gui.template_wizard's own docstring for the rollout history), so this
    confirms the button LIST tracks the spec registry -- not that some
    templates are excluded (there's a dedicated unit test for that,
    gui.template_wizard's own test_get_wizard_spec_returns_none_for_an
    _unregistered_template).
    """
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.template_wizard import get_wizard_spec

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    for scenario_name, path in widget._template_paths.items():
        if get_wizard_spec(path.name) is None:
            continue
        # Has one: Customize and open... is enabled for its card (UI audit
        # B12: the details' button, for the card selected).
        button = _customize_button(widget, scenario_name)
        assert button.isEnabled()


def test_customize_clicked_emits_scenario_customized_on_accept(qtbot, monkeypatch):
    """Customize, accepted, hands on the customized template."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    monkeypatch.setattr(TemplateCustomizeWizard, "exec",
                         lambda self: TemplateCustomizeWizard.DialogCode.Accepted)

    emitted = []
    widget.scenario_customized.connect(lambda scenario: emitted.append(scenario))
    _customize_button(widget, "03 - GEO station-keeping").click()

    assert len(emitted) == 1
    assert emitted[0].name == "03 - GEO station-keeping"


def test_customize_clicked_emits_nothing_on_cancel(qtbot, monkeypatch):
    """Customize, cancelled, hands on nothing."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    monkeypatch.setattr(TemplateCustomizeWizard, "exec",
                         lambda self: TemplateCustomizeWizard.DialogCode.Rejected)

    emitted = []
    widget.scenario_customized.connect(lambda scenario: emitted.append(scenario))
    _customize_button(widget, "03 - GEO station-keeping").click()

    assert emitted == []


def test_the_customize_wizard_is_freed_after_its_use(qtbot, monkeypatch):
    """Each wizard has hundreds of widgets: none stays once the click is
    done (decision FAST-8)."""
    from PySide6.QtCore import QTimer

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    shown, freed, emitted = [], [], []

    def accept(wizard):
        shown.append(wizard.windowTitle())
        wizard.destroyed.connect(lambda: freed.append(True))
        return TemplateCustomizeWizard.DialogCode.Accepted

    monkeypatch.setattr(TemplateCustomizeWizard, "exec", accept)
    widget.scenario_customized.connect(emitted.append)
    QTimer.singleShot(0, _customize_button(widget, "03 - GEO station-keeping").click)
    qtbot.waitUntil(lambda: bool(freed))
    assert len(shown) == len(emitted) == 1 and widget.findChildren(TemplateCustomizeWizard) == []


def test_customize_clicked_is_independent_of_the_lists_current_selection(qtbot, monkeypatch):
    """Regression test for the earlier (replaced) design, where a single
    shared "Customize..." button only worked for whatever template was
    currently selected in the list above. Since UI audit B12 the details'
    Customize and open... acts on the card selected last, whatever was
    selected before it.
    """
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.select(0)  # "01 - Two-body circular orbit" -- unrelated to '18'

    monkeypatch.setattr(TemplateCustomizeWizard, "exec",
                         lambda self: TemplateCustomizeWizard.DialogCode.Accepted)

    emitted = []
    widget.scenario_customized.connect(lambda scenario: emitted.append(scenario))
    _customize_button(widget, "18 - LEO station-keeping").click()

    assert len(emitted) == 1
    assert emitted[0].name == "18 - LEO station-keeping"


def test_selecting_an_item_enables_open_and_shows_its_description(qtbot):
    """Selecting a row enables Open and shows its description."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    widget.select(0)

    assert widget.open_template_button.isEnabled()
    assert len(widget.description_label.text()) > 50


def test_open_template_button_emits_the_matching_path(qtbot):
    """Open hands on the selected template's file."""
    from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR, LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.select(0)

    emitted = []
    widget.path_chosen.connect(lambda path: emitted.append(path))
    widget.open_template_button.click()

    assert len(emitted) == 1
    assert emitted[0].parent == TEMPLATES_DIR
    assert emitted[0].name.startswith("01_")


def test_double_click_opens_the_template(qtbot):
    """Double-clicking a card opens that template, once."""
    from PySide6.QtCore import Qt

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.show()

    emitted = []
    widget.path_chosen.connect(lambda path: emitted.append(path))
    qtbot.mouseDClick(widget.cards[2], Qt.MouseButton.LeftButton)

    assert len(emitted) == 1
    assert emitted[0].name.startswith("03_")
    assert widget.selected_card() is widget.cards[2]  # a double-click also selects the card


def test_browse_emits_the_picked_path(qtbot, monkeypatch, tmp_path):
    """Browse hands on the file picked."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    picked = tmp_path / "my_scenario.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(picked), "")))

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    emitted = []
    widget.path_chosen.connect(lambda path: emitted.append(path))

    widget.browse_button.click()

    assert emitted == [picked]


def test_browse_cancelled_emits_nothing(qtbot, monkeypatch):
    """Cancelling Browse hands on nothing."""
    from PySide6.QtWidgets import QFileDialog

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    monkeypatch.setattr(QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    emitted = []
    widget.path_chosen.connect(lambda path: emitted.append(path))

    widget.browse_button.click()

    assert emitted == []


def test_content_is_wrapped_in_a_resizable_scroll_area(qtbot):
    """Regression guard for a real bug, found from a user screenshot
    taken while resizing/maximizing the main window: this tab's content
    (18 template rows, the description label, and one standalone
    "Customize: <template name>..." button per template -- see
    _build_customize_buttons) is tall enough to exceed a real window's
    available height. Before this fix, everything was added straight to
    this widget's own top-level layout with no QScrollArea, so squeezing
    it into less height than it needed didn't clip cleanly -- QLabel
    does not clip wrapped text to its own allocated rect, so
    description_label's text painted past its own boundary and visibly
    overlapped the list widget above it. Matches the same pattern
    scenario_editor.ScenarioEditorWidget and spacecraft_editor.py's
    _scrollable() already use for this exact reason.
    """
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)

    # Each of Home's three columns scrolls on its own (M3); the details
    # column holds the description.
    scroll_area = widget.description_scroll
    assert scroll_area.widgetResizable()
    # description_label must live inside the scroll area's own content
    # widget, not directly on widget's top-level layout.
    content = scroll_area.widget()
    assert widget.description_label in content.findChildren(type(widget.description_label))


def test_description_label_is_never_squeezed_below_its_needed_height(app_look, qtbot):
    """A real window resized/maximized smaller than this tab's natural
    content height must not reproduce the overlapping-text bug: the
    QScrollArea should scroll instead of shrinking description_label
    below what it needs to render without clipping/overlap -- same
    verification approach as
    test_propagation_setup_dialog.test_srp_pointer_label_gets_its_full_wrapped_height_not_clipped,
    which caught a real instance of this same QLabel-overflow failure
    mode elsewhere in this app.
    """
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.select(0)  # gives description_label real, long text to wrap

    widget.resize(500, 150)  # far shorter than this tab's natural content height
    widget.show()
    for _ in range(3):
        QApplication.processEvents()

    label = widget.description_label
    needed_height = label.heightForWidth(label.geometry().width())
    assert label.geometry().height() >= needed_height


def test_a_malformed_template_is_skipped_not_crashed_on(qtbot, monkeypatch, tmp_path):
    """A template file that is not JSON is left out of the list."""
    from spacemissionstudio.gui import load_scenario_widget

    broken_dir = tmp_path / "templates"
    broken_dir.mkdir()
    (broken_dir / "broken.json").write_text("not valid json at all")
    monkeypatch.setattr(load_scenario_widget, "TEMPLATES_DIR", broken_dir)

    widget = load_scenario_widget.LoadScenarioWidget()
    qtbot.addWidget(widget)

    assert len(widget.cards) == 0


def test_description_renders_headings_and_bullets(qtbot):
    """A description's headings become bold, its bullets list items and its
    text is escaped, not interpreted."""
    from spacemissionstudio.gui.load_scenario_widget import description_html

    html_text = description_html("Summary line.\n\nTry changing:\n- First <one>\n- Second")
    assert "<b>Try changing</b>" in html_text
    assert html_text.count("<li>") == 2
    assert "&lt;one&gt;" in html_text  # escaped, never interpreted
    assert "<p" in html_text and "Summary line." in html_text


def test_selected_templates_title_and_description_are_visible_without_scrolling_the_tab(app_look, qtbot):
    """The description used to sit below the 20-row list, off-screen."""
    from PySide6.QtWidgets import QApplication

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.resize(560, 700)
    widget.show()
    widget.select(4)
    for _ in range(3):
        QApplication.processEvents()
    assert widget.description_title.text() == widget.cards[4].name
    top_of_card = widget.description_scroll.mapTo(widget, widget.description_scroll.rect().topLeft()).y()
    assert top_of_card < widget.height() - 100  # the card starts well inside the visible tab


def test_the_selected_templates_title_stays_readable(qtbot, restored_theme):
    """Selected rows are a light tint; the selected title was once drawn
    white on it (contrast ~1.3:1). It must keep at least WCAG AA's 4.5:1
    against the selection colour."""
    from PySide6.QtGui import QColor

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.theme import PALETTE, apply_theme

    apply_theme(restored_theme, "light")

    def luminance(color):
        channels = []
        for c in (color.redF(), color.greenF(), color.blueF()):
            channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.show()
    row = widget.select(0)
    row.title_label.ensurePolished()
    text = row.title_label.palette().color(row.title_label.foregroundRole())
    lighter, darker = sorted((luminance(text), luminance(QColor(PALETTE["selected"]))), reverse=True)
    assert (lighter + 0.05) / (darker + 0.05) >= 4.5
    assert row.is_selected() and row.title_label.property("role") == "heading"  # a card's title is semibold
    from PySide6.QtGui import QFont

    assert row.title_label.font().weight() >= QFont.Weight.DemiBold


def test_every_customize_button_is_inside_the_list(app_look, qtbot):
    """In the main window the template grid is narrower than when its cards
    were first laid out; the cards follow it, so each card stays inside the
    grid instead of past its right edge, and the details' Customize and
    open... (UI audit B12: a card has no buttons) is inside the details."""
    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.resize(1440, 900)  # [px]
    window.show()
    qtbot.waitExposed(window)
    widget = window.findChildren(LoadScenarioWidget)[0]
    viewport = widget.grid_scroll.viewport()
    cards = list(widget.cards)
    assert cards

    def outside():
        return [c.accessibleName() for c in cards if c.mapTo(viewport, c.rect().topRight()).x() >= viewport.width()]

    qtbot.waitUntil(lambda: outside() == [], timeout=3000)  # the grid lays its cards out again on its own time
    widget.select(0)
    button, details = widget.customize_template_button, widget.description_scroll.viewport()
    qtbot.waitUntil(button.isVisible)
    assert button.mapTo(details, button.rect().topRight()).x() < details.width()


def test_the_details_buttons_go_one_above_the_other_when_they_do_not_fit(app_look, qtbot):
    """The details column's Open template and Customize and open... sit side
    by side while they fit. When they are wider than the column (a larger
    font; on the Windows runner a worker without the style sheet gave 169
    and 266 px in a column of 320 px), Customize and open... goes below
    Open template instead of past the column's right edge, where nothing
    could reach it (the horizontal scroll bar is off)."""
    from PySide6.QtGui import QFont

    from spacemissionstudio.gui.load_scenario_widget import LoadScenarioWidget
    from spacemissionstudio.gui.theme import PAGE_INSET

    widget = LoadScenarioWidget()
    qtbot.addWidget(widget)
    widget.resize(1440, 900)  # [px]
    widget.show()
    qtbot.waitExposed(widget)
    widget.select(0)
    first, second = widget.open_template_button, widget.customize_template_button
    details = widget.description_scroll.viewport()
    qtbot.waitUntil(second.isVisible)
    # The largest font with which each button fits the column alone but
    # the two do not fit side by side (the native style's buttons, as on
    # the Windows runner, are wider than the theme's at the same size).
    room = details.width() - 2 * PAGE_INSET  # [px] the column's margins at most
    for size in range(40, 9, -1):  # [px]
        big = QFont(first.font())
        big.setPixelSize(size)
        for button in (first, second):
            button.setFont(big)
        hints = (first.sizeHint().width(), second.sizeHint().width())
        if max(hints) <= room < sum(hints):
            break
    else:
        pytest.fail(f"no font size makes the buttons too wide for one row of {details.width()} px")

    def inside(button):
        corner = button.mapTo(details, button.rect().topRight())
        whole = button.width() >= button.sizeHint().width()  # its text is not cut
        return whole and corner.x() < details.width() and button.mapTo(details, button.rect().topLeft()).x() >= 0

    qtbot.waitUntil(lambda: inside(first) and inside(second), timeout=3000)
    assert second.mapTo(details, second.rect().topLeft()).y() > first.mapTo(details, first.rect().bottomLeft()).y()
