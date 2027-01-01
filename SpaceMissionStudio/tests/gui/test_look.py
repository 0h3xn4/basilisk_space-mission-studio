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
"""The look of the app, as the visual review of January 2027 left it
(decisions LK-1 to LK-19): what was cut, out of line or not to be seen on
the pictures of every window, measured on the widgets themselves."""

import re
from pathlib import Path

import numpy as np
import pytest

from spacemissionstudio.schema import load_scenario

pytestmark = pytest.mark.requires_gui

_ROOT = Path(__file__).resolve().parents[2]
_TEMPLATES = _ROOT / "spacemissionstudio" / "scenarios" / "templates"


def _template(number: str) -> Path:
    return next(_TEMPLATES.glob(f"{number}_*.json"))


def _shown(qtbot, widget, width: int, height: int):
    qtbot.addWidget(widget)
    widget.resize(width, height)
    widget.show()
    qtbot.waitExposed(widget)
    return widget


# -- measures shared with the C++ pages ------------------------------------------------------------

def test_the_cpp_forms_take_the_measures_of_the_theme():
    """cpp/controls/measures.h repeats the theme's sizes: a number changed on one side only would line the C++
    pages up differently from the Python ones."""
    from spacemissionstudio.gui.theme import FIELD_WIDTH, GROUP_TITLE_HEIGHT, LABEL_COLUMN_MAX_PX, ROW_HEIGHT, SPACE

    header = (_ROOT / "cpp" / "controls" / "measures.h").read_text(encoding="utf-8")
    found = {name: int(value) for name, value in re.findall(r"constexpr int (k\w+) = (\d+);", header)}
    assert found == {**found, "kSpaceSmall": SPACE["sm"], "kSpaceMedium": SPACE["md"],
                     "kNumberWidth": FIELD_WIDTH["number"], "kVectorWidth": FIELD_WIDTH["vector"],
                     "kVectorLeastWidth": FIELD_WIDTH["vector_min"], "kChoiceWidth": FIELD_WIDTH["choice"],
                     "kRowHeight": ROW_HEIGHT, "kGroupTitle": GROUP_TITLE_HEIGHT, "kLabelWidth": LABEL_COLUMN_MAX_PX}


# -- forms ------------------------------------------------------------------------------------------

def test_an_optional_group_that_is_off_takes_the_height_of_its_title(app_look, qtbot):
    """LK-1: a group turned off kept the room of a second title under it."""
    from PySide6.QtWidgets import QGroupBox, QLineEdit, QVBoxLayout, QWidget

    from spacemissionstudio.gui.theme import GROUP_TITLE_HEIGHT
    from spacemissionstudio.gui.widgets import collapse_optional_groups

    page = QWidget()
    column = QVBoxLayout(page)
    group = QGroupBox("Station keeping")
    group.setCheckable(True)
    group.setChecked(False)
    QVBoxLayout(group).addWidget(QLineEdit())
    column.addWidget(group)
    column.addStretch(1)
    collapse_optional_groups(page)
    _shown(qtbot, page, 400, 400)
    assert group.height() == GROUP_TITLE_HEIGHT
    group.setChecked(True)
    qtbot.waitUntil(lambda: group.height() > GROUP_TITLE_HEIGHT + 20)


def test_a_capped_column_gives_wrapped_text_the_height_it_needs(app_look, qtbot):
    """LK-13: on a page wider than its form, the height was asked for at the page's width, where a text wraps onto
    fewer lines; the last line of each was cut off."""
    from PySide6.QtWidgets import QLabel, QWidget

    from spacemissionstudio.gui.flow_layout import CappedColumn

    page = QWidget()
    column = CappedColumn(300, page)
    column.setContentsMargins(10, 0, 10, 0)
    text = QLabel("a word and another word " * 20)
    text.setWordWrap(True)
    text.setMaximumWidth(300)
    column.addWidget(text)
    column.addStretch(1)
    _shown(qtbot, page, 1200, 30)
    assert column.heightForWidth(1200) == column.heightForWidth(320) > column.heightForWidth(320) // 2
    page.resize(1200, column.heightForWidth(1200))
    assert text.x() == 10 and text.width() == 300
    assert text.height() >= text.heightForWidth(300)


def test_a_line_of_widgets_stands_at_its_middle(qtbot):
    """LK-2: a label beside a button read higher than the button's text."""
    from PySide6.QtWidgets import QWidget

    from spacemissionstudio.gui.flow_layout import FlowLayout

    def heights(level):
        holder = QWidget()
        flow = FlowLayout(holder, level=level)
        low, tall = QWidget(), QWidget()
        low.setFixedWidth(40)
        low.setMinimumHeight(16)
        tall.setFixedSize(40, 30)
        for widget in (low, tall):
            widget.sizeHint = widget.minimumSize
            flow.addWidget(widget)
        _shown(qtbot, holder, 200, 60)
        return low.geometry(), tall.geometry()

    low, tall = heights(level=False)
    assert abs(low.center().y() - tall.center().y()) <= 1
    low, tall = heights(level=True)
    assert low.top() == tall.top() and low.height() == tall.height()


def test_a_choice_without_entries_says_none(app_look, qtbot):
    """LK-14: an empty Spacecraft field looked broken before the first run."""
    from PySide6.QtGui import QImage

    from spacemissionstudio.gui.widgets import ComboBox

    def dark_pixels(box):
        _shown(qtbot, box, 160, 32)
        image = box.grab().toImage().convertToFormat(QImage.Format.Format_Grayscale8)
        inside = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())[8:-8, 10:110]
        return int((inside < 160).sum())

    empty, blank = ComboBox(), ComboBox()
    blank.addItem("")
    assert dark_pixels(empty) > 20 and dark_pixels(blank) == 0


# -- Home --------------------------------------------------------------------------------------------

def test_every_template_card_shows_the_satellite_its_mission_flies():
    """LK-10: the picture of a card is the gallery's picture of the template's own (first) 3D model."""
    from spacemissionstudio.engine import satellite_gallery as gallery

    of_picture = {satellite.picture: satellite for satellite in gallery.SATELLITES}
    wrong = []
    for path in sorted(_TEMPLATES.glob("*.json")):
        number = path.name[:2]
        picture = gallery.mission_picture(number)
        models = {gallery.model_sha256(sc) for sc in load_scenario(path).spacecraft if sc.model is not None}
        offered = {gallery.model_sha256(gallery.source_spacecraft(variant))
                   for variant in of_picture[picture].variants} if picture in of_picture else set()
        if picture is None or not picture.is_file() or not models & offered:
            wrong.append(number)
    assert wrong == []
    assert gallery.mission_picture("99") is None


def test_the_picture_of_a_card_is_read_when_it_is_first_painted(app_look, qtbot):
    """LK-10: 57 pictures read at the start would slow Home's first show down."""
    from spacemissionstudio.gui.load_scenario_widget import _CardPicture

    picture = _CardPicture("23")
    qtbot.addWidget(picture)
    assert picture._pixmap is None
    picture.grab()
    assert not picture._pixmap.isNull() and picture._pixmap.width() <= picture.width() * picture.devicePixelRatioF()


def test_the_start_buttons_icon_has_the_colour_of_its_text(app_look, qtbot):
    """LK-9: with a scenario open the button is white, and its icon was white on it."""
    from spacemissionstudio.gui.home_start import StartCard
    from spacemissionstudio.gui.theme import TOKENS

    card = StartCard()
    qtbot.addWidget(card)
    card.show_starter(_template("22"), "22 - Starter", "Orbit only")
    for primary, token in ((True, "text.on_accent"), (False, "text.primary")):
        card.set_primary(primary)
        image = card.button.icon().pixmap(32, 32).toImage()
        colours = {image.pixelColor(x, y).name().upper() for x in range(image.width()) for y in range(image.height())
                   if image.pixelColor(x, y).alpha() == 255}
        assert colours == {TOKENS[token].upper()}


# -- the window --------------------------------------------------------------------------------------

def test_every_area_is_on_the_rail_without_scrolling_at_1280_by_720(app_look, qtbot, monkeypatch):
    """LK-11: sixteen icons need 667 px, and a small laptop's window has 610: the rail scrolled, with a bar as wide
    as a quarter of it. The icons stand closer there, and at their own height once there is room."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = _shown(qtbot, MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False), 1280, 720)
    rail, scroll = window.shell.rail, window.shell.rail_scroll
    qtbot.waitUntil(lambda: rail.compact)
    qtbot.waitUntil(lambda: not scroll.verticalScrollBar().isVisible())
    assert scroll.verticalScrollBar().maximum() == 0
    window.resize(1440, 900)
    qtbot.waitUntil(lambda: not rail.compact)
    assert scroll.verticalScrollBar().maximum() == 0


def test_a_long_message_ends_before_the_status_bars_entries(app_look, qtbot):
    """LK-17: a run's progress cut "Running 23 - Starter: complete small-sate" in the middle of a word."""
    from PySide6.QtWidgets import QLabel

    from spacemissionstudio.gui.app_shell import MessageBar

    bar = MessageBar()
    entry = QLabel("Run 1: done")
    entry.setFixedWidth(200)
    bar.addPermanentWidget(entry)
    _shown(qtbot, bar, 400, 32)
    bar.showMessage("Running a scenario whose name is a good deal longer than the room that is left for it")
    gap = bar.grab().copy(entry.x() - 12, 6, 8, 20).toImage()
    colours = {gap.pixel(x, y) for x in range(gap.width()) for y in range(gap.height())}
    assert len(colours) == 1  # no letter reaches the entry


# -- tables and numbers --------------------------------------------------------------------------------

def test_a_cell_shows_nine_digits_and_its_editor_all_of_them(qtbot):
    """LK-16: a mass worked out from a model showed sixteen digits, cut at the column's edge."""
    from PySide6.QtWidgets import QStyleOptionViewItem

    from spacemissionstudio.gui.budgets_area import Column, EditableTable, number_text, shown_number

    assert shown_number(1166.8099457396097) == "1166.80995" and number_text(1166.8099457396097) == "1166.8099457396097"
    assert [shown_number(v) for v in (None, 0.0, 50.1, 1e-12, 123456789.0)] == ["", "0", "50.1", "1e-12", "123456789"]

    table = EditableTable("Masses", "No masses")
    qtbot.addWidget(table)
    table.set_rows([1166.8099457396097], [Column("Mass [kg]", lambda mass: mass, kind="number")])
    option, index = QStyleOptionViewItem(), table.model.index(0, 0)
    table.view.itemDelegate().initStyleOption(option, index)
    assert option.text == "1166.80995" and table.cell(0, 0) == "1166.8099457396097"  # the copy takes all of them


def test_a_reported_value_that_is_missing_is_a_dash():
    """A link margin outside a pass read "nan", and its change "+nan"."""
    from spacemissionstudio.gui.mission_output_widget import _format_change, _format_value

    assert _format_value(float("nan")) == "–" and _format_change(float("nan"), ["11.3", "–"]) == "–"
    assert _format_value(11.2998) == "11.2998"


def test_the_sky_views_labels_keep_clear_of_each_other(app_look, qtbot):
    """LK-12: names of sensors, axes and bodies lay over each other, and one outside the map was white on white."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QImage, QPainter

    from spacemissionstudio.gui.sky_view_widget import SkyCanvas

    canvas = SkyCanvas()
    qtbot.addWidget(canvas)
    canvas.resize(600, 320)
    image = QImage(600, 320, QImage.Format.Format_ARGB32)
    painter = QPainter(image)
    for name in ("css-1", "+Z", "Sun", "Moon"):
        canvas._text(painter, QPointF(598.0, 160.0), 4.0, name)
    painter.end()
    placed = canvas._placed
    assert len(placed) == 4
    assert not any(a.intersects(b) for k, a in enumerate(placed) for b in placed[:k])
    assert all(canvas.rect().toRectF().contains(plate) for plate in placed)


# -- the Customize window of a template -------------------------------------------------------------

@pytest.fixture
def wizard(app_look, qtbot):
    """The Customize window of template 23, a detailed satellite."""
    from spacemissionstudio.gui.template_wizard import TemplateCustomizeWizard, get_wizard_spec

    path = _template("23")
    dialog = TemplateCustomizeWizard(load_scenario(path), get_wizard_spec(path.name))
    qtbot.addWidget(dialog)
    dialog.show()
    return dialog


def test_a_click_on_a_section_scrolls_to_it(wizard):
    """LK-5: the list marked the section, and the page beside it stayed where it was."""
    last = len(wizard._field_pages) // 2
    wizard.show_page(last)
    page, view = wizard._field_pages[last], wizard._scroll
    shown_at = page.mapTo(view.viewport(), page.rect().topLeft()).y()
    assert view.verticalScrollBar().value() > 0
    assert shown_at == 0 or view.verticalScrollBar().value() == view.verticalScrollBar().maximum()


def test_the_customize_window_leaves_the_3d_models_lists_to_the_model_editor(wizard):
    """LK-5: 154 parts with their groups, faces and mounts made hundreds of rows named after a list index."""
    from spacemissionstudio.gui.wizard_settings import setting_paths

    lists = {path[3] for path in setting_paths(wizard._scenario) if path[2:3] == ("model",) and len(path) > 3}
    assert not lists & {"parts", "groups", "joints", "face_properties", "equipment"}


@pytest.mark.parametrize("name, unit", [("max_rate_deg_s", "deg/s"), ("max_dipole_a_m2", "A*m^2"), ("dry_mass_kg", "kg")])
def test_a_generated_field_takes_its_unit_from_its_name(name, unit):
    """LK-5: "rate_deg_s" was shown in seconds, a dipole in square metres."""
    from spacemissionstudio.gui.wizard_settings import _meta_from_name

    assert _meta_from_name(name).suffix.strip() == unit


@pytest.mark.parametrize("numeric, place", [((0,), "left"), ((), "right")])
def test_the_sort_arrow_keeps_clear_of_its_heading(app_look, qtbot, numeric, place):
    """LK-20: the arrow lay over the end of a right-aligned heading ("point" in Results > Sweep)."""
    from spacemissionstudio.gui.data_table import DataTable, Row

    table = DataTable("none")
    qtbot.addWidget(table)
    table.set_table(["", "value"], [Row(["1", "2"])], numeric=numeric, stretch=1)  # no heading: all that is drawn is the arrow
    table.set_sortable(0)
    table.view.setColumnWidth(0, 80)
    table.resize(400, 160)
    table.show()
    header = table.view.horizontalHeader()
    image = header.grab().toImage().scaled(header.size())
    ground = image.pixelColor(40, 3)
    drawn = [x for x in range(2, 78) if any(image.pixelColor(x, y) != ground for y in range(3, header.height() - 3))]
    assert drawn and ((max(drawn) < 20) if place == "left" else (min(drawn) > 50))


def test_a_small_spread_is_in_metres():
    """LK-22: "0.000774 km" was hard to read on a Monte Carlo tile."""
    from spacemissionstudio.gui.monte_carlo_results_widget import _km

    assert [_km(v) for v in (0.774, 1068.0, 1e-5, 0.0)] == ["0.774 m", "1.07 km", "0 km", "0 km"]


def test_the_debug_runs_commands_have_a_frame(qtbot):
    """LK-21: Continue, Pause, Step and Run to looked like plain text."""
    from PySide6.QtGui import QAction

    from spacemissionstudio.gui.run_page import RunPage

    page = RunPage()
    qtbot.addWidget(page)
    page.set_debug_actions([QAction("Pause", page)])
    assert page.debug_buttons["Pause"].property("variant") == "secondary"
