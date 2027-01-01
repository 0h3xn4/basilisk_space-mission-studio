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


"""A typed number is never silently stored as another one (audit 2026-12):
a value typed outside a field's range is kept as typed and marked as an
error that stops Run (HF-03), and "6,928" (6928 or 6.928?) is not read at
all (HF-04)."""

from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


def _type(qtbot, box, text: str, enter: bool = True) -> None:
    """Select the box's text and type ``text`` as a user does, key by key."""
    from PySide6.QtCore import Qt

    box.setFocus()
    box.selectAll()
    qtbot.keyClicks(box, text)
    if enter:
        qtbot.keyClick(box, Qt.Key.Key_Return)


@pytest.fixture
def form(qtbot):
    """A form with an inclination (0 to 180 deg), a semi-major axis and a count."""
    from PySide6.QtWidgets import QFormLayout, QLineEdit, QWidget

    from spacemissionstudio.gui.widgets import NumberField, SpinBox

    page = QWidget()
    layout = QFormLayout(page)
    page.inc = NumberField("deg", 0.0, 180.0, decimals=4, value=97.59)  # [deg]
    page.sma = NumberField("km", 6378.0, 1.0e6, decimals=2, value=7000.0)  # [km]
    page.count = SpinBox()
    page.count.setRange(0, 10)
    page.other = QLineEdit()
    for label, widget in (("Inclination", page.inc), ("Semi-major axis", page.sma), ("Count", page.count),
                          ("Other", page.other)):
        layout.addRow(label, widget)
    qtbot.addWidget(page)
    page.show()
    return page


@pytest.mark.parametrize("enter", [True, False], ids=["enter", "focus-out"])
def test_an_out_of_range_value_is_kept_as_typed_and_marked(qtbot, form, enter):
    """197.59 typed into a 0 to 180 field: the box held 19.0, the last
    prefix in range, with no mark. Now it holds and shows 197.59, and the
    field says why it is wrong."""
    from spacemissionstudio.gui.feedback import field_error_text
    from spacemissionstudio.gui.widgets import typed_problem_boxes

    _type(qtbot, form.inc, "197.59", enter=enter)
    form.other.setFocus()
    assert form.inc.value() == 197.59  # [deg] not 19.0
    assert form.inc.cleanText() == "197.59"
    assert form.inc.typed_problem() == "197.59 is outside this field's range (0 to 180)"
    assert field_error_text(form.inc) == form.inc.typed_problem() and form.inc.property("state") == "error"
    assert typed_problem_boxes(form) == [form.inc]
    assert form.inc.out_of_range_value() is None  # not a value from a file: no "kept from the file" warning


def test_a_corrected_value_clears_the_mark(qtbot, form):
    """Typing a value in range again (even the prefix Qt kept) ends it."""
    from spacemissionstudio.gui.feedback import field_error_text

    _type(qtbot, form.inc, "197.59")
    _type(qtbot, form.inc, "19")
    assert form.inc.value() == 19.0 and form.inc.typed_problem() is None  # [deg]
    assert field_error_text(form.inc) == "" and form.inc.property("state") != "error"
    _type(qtbot, form.inc, "400")
    form.inc.setValue(97.59)  # [deg] set from the scenario again
    assert form.inc.typed_problem() is None and form.inc.value() == 97.59  # [deg]


def test_an_integer_field_keeps_its_out_of_range_value_too(qtbot, form):
    """25 typed into a 0 to 10 count was cut to 2 (Qt refused the 5)."""
    _type(qtbot, form.count, "25")
    assert form.count.value() == 25 and form.count.typed_problem() == "25 is outside this field's range (0 to 10)"


@pytest.mark.parametrize("enter", [True, False], ids=["enter", "focus-out"])
def test_an_ambiguous_comma_is_not_read(qtbot, form, enter):
    """"6,928" in the semi-major axis became 6.928 km (and on focus-out Qt
    dropped the comma: 6928 km). Now it is not read: the box shows the text,
    keeps 7000 km and names both readings."""
    from spacemissionstudio.gui.widgets import typed_problem_boxes

    _type(qtbot, form.sma, "6,928", enter=enter)
    form.other.setFocus()
    assert form.sma.value() == 7000.0  # [km] the value before the edit, not 6.928 or 6.92
    assert form.sma.cleanText() == "6,928"
    assert form.sma.typed_problem() == ("6,928 can be read as 6928 or 6.928: type it without the comma, or with a "
                                        "point as the decimal sign")
    assert typed_problem_boxes(form) == [form.sma]
    _type(qtbot, form.sma, "6928")
    assert form.sma.value() == 6928.0 and form.sma.typed_problem() is None  # [km]


@pytest.mark.parametrize("text, value", [("6928,5", 6928.5), ("0,928", 0.928), ("1,5", 1.5), ("1,5000", 1.5),
                                         ("6928.5", 6928.5)])
def test_a_comma_that_can_only_be_a_decimal_sign_still_works(qtbot, text, value):
    """A single comma is a decimal sign wherever it cannot be a thousands
    separator."""
    from spacemissionstudio.gui.widgets import NumberField

    box = NumberField("", 0.0, 1.0e6, decimals=2, value=1.0)
    qtbot.addWidget(box)
    box.show()
    _type(qtbot, box, text)
    assert box.value() == value


@pytest.fixture
def window(qtbot, monkeypatch, tmp_path):
    """A main window with template 22 open."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    w = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(w)
    assert w.open_path(_TEMPLATES / "22_starter_first_leo_satellite.json")
    w.show()
    return w


def test_a_typed_out_of_range_inclination_is_an_error_that_stops_run(qtbot, window):
    """Template 22's inclination typed as 197.59: the scenario kept 19.0
    and nothing said so. Now the scenario holds 197.59, Problems lists an
    error naming the field, and Run is off until it is corrected."""
    editor = window.scenario_editor
    editor.show_spacecraft(0)
    orbit = editor._spacecraft_nodes[0].form.orbit_widget
    _type(qtbot, orbit.inc_deg, "197.59")
    editor.flush_forms()
    editor.revalidate()
    errors = [text for severity, text in editor.problems if severity == "error"]
    assert any(text.startswith("my-sat: ") and "197.59 is outside this field's range (0 to 180)" in text
               for text in errors), errors
    assert window._run_blocker()
    assert editor._draft_scenario().spacecraft[0].orbit.inclination_deg == 197.59  # [deg] not 19.0
    error = next(text for text in errors if "197.59" in text)
    editor.show_scenario_page()
    window.problems_widget.activated.emit(error)  # Problems opens the field
    assert editor.page_tree.current_page() is editor._spacecraft_nodes[0].holder or orbit.inc_deg.hasFocus()

    _type(qtbot, orbit.inc_deg, "97.59")
    editor.flush_forms()
    editor.revalidate()
    assert not [text for severity, text in editor.problems if severity == "error"]
    assert editor._draft_scenario().spacecraft[0].orbit.inclination_deg == 97.59  # [deg]


@pytest.fixture
def german_locale():
    """The system locale of a German desktop, for the widgets made in the test."""
    from PySide6.QtCore import QLocale

    before = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.German, QLocale.Country.Germany))
    yield
    QLocale.setDefault(before)


def test_the_plan_pages_numbers_read_a_point_on_a_german_desktop(qtbot, german_locale):
    """HF-O4: Plan's robustness fields followed the system locale, so on a
    German desktop "0.25" did not read as a quarter while every other field
    of the app wants a point."""
    from spacemissionstudio.gui.plan_widget import PlanWidget

    page = PlanWidget()
    qtbot.addWidget(page)
    page.show()
    for box in (page.lost_spin, page.spread_spin):
        _type(qtbot, box, "0.25")
        assert box.value() == 0.25 and box.cleanText() == "0.25"  # [-]
    _type(qtbot, page.sigma_spin, "1.5")
    assert page.sigma_spin.value() == 1.5  # [dB]


@pytest.mark.parametrize("text, value", [("12.5", 12.5), (" 12,5 ", 12.5), ("-0,125", -0.125), ("1,5e-3", 1.5e-3),
                                         ("1250", 1250.0)])
def test_a_table_cell_reads_a_decimal_comma_as_the_fields_do(text, value):
    """End-to-end test 2027-01, E2E-27: "12,5" worked in a field and was
    "not a number" in a table."""
    from spacemissionstudio.gui.units import typed_number

    assert typed_number(text) == value


@pytest.mark.parametrize("text, why", [("1,250", "can be read as 1250 or 1.250"), ("1.250,5", "is not a number"),
                                       ("1,2,3", "is not a number"), ("abc", "is not a number"), ("", "not a number")])
def test_a_table_cell_says_why_a_number_is_not_taken(text, why):
    """A comma that can mean two values, a factor of 1000 apart, is asked about."""
    from spacemissionstudio.gui.units import typed_number

    with pytest.raises(ValueError, match=why):
        typed_number(text)


def test_the_tables_take_a_decimal_comma(qtbot):
    """The instruments and the facets, two tables with their own reading."""
    from spacemissionstudio.gui.data_handling_editor import InstrumentTableWidget
    from spacemissionstudio.gui.facet_editor import FacetTableWidget
    from spacemissionstudio.schema.scenario import FacetConfig, InstrumentConfig

    instruments, facets = InstrumentTableWidget(), FacetTableWidget()
    for table in (instruments, facets):
        qtbot.addWidget(table)
    instruments.from_list([InstrumentConfig("camera", 4.0e3)])
    instruments.table.item(0, 1).setText("12,5")
    assert instruments.to_list()[0].data_rate_bps == 12500.0
    facets.from_list([FacetConfig(name="top", area_m2=1.0, normal_b=[0.0, 0.0, 1.0], location_b=[0.0, 0.0, 0.5])])
    column = next(c for c in range(facets.table.columnCount())
                  if facets.table.horizontalHeaderItem(c).text().startswith("Area"))
    facets.table.item(0, column).setText("0,75")
    assert facets.to_list()[0].area_m2 == 0.75
