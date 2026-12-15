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


"""A unit typed after a number is read and converted, never dropped
(model editor review 2026-12, ME-01): "12 mm" typed into a field in m gave
12 m, because the field refused the keys " mm" one by one without a sign.
Now "12 mm" is 0.012 m, and a unit the field cannot take is kept as typed
and marked as an error. The field shows its own unit afterwards (HF-14)."""

import math
from pathlib import Path

import pytest

pytestmark = pytest.mark.requires_gui

_TEMPLATES = Path(__file__).resolve().parents[2] / "spacemissionstudio" / "scenarios" / "templates"


# -- the conversion (no window) ----------------------------------------------------------------------

@pytest.mark.parametrize("number, typed, field, value", [
    ("12", "mm", "m", 0.012), ("3", "ft", "m", 0.9144), ("1", "in", "m", 0.0254), ("2.5", "cm", "m", 0.025),
    ("0.5", "m", "km", 0.0005), ("12,5", "mm", "m", 0.0125), ("1e-3", "km", "m", 1.0),
    ("180", "deg", "rad", math.pi), ("1", "rad", "°", math.degrees(1.0)), ("30", "arcmin", "°", 0.5),
    ("500", "g", "kg", 0.5), ("2", "h", "min", 120.0), ("1.5", "min", "s", 90.0), ("3", "days", "h", 72.0),
    ("10", "RPM", "°/s", 60.0), ("1", "g·cm²", "kg·m²", 1e-7), ("1", "g*cm^2", "kg·m²", 1e-7),
    ("5", "mN*m", "N·m", 0.005), ("2", "Mbit/s", "kbit/s", 2000.0), ("300", "K", "°C", 26.85),
    ("20", "°C", "K", 293.15), ("68", "°F", "°C", 20.0), ("12", "MM", "m", 0.012), ("10", "h", "h LTAN", 10.0),
    ("12", "m", "m", 12.0), ("12", "", "m", 12.0),
])
def test_a_typed_unit_converts_to_the_fields_unit(number, typed, field, value):
    """Each unit converts exactly where the factor is exact (3 ft is 0.9144 m,
    not 0.9144000000000001), and pi cancels (10 RPM is 60 °/s)."""
    from spacemissionstudio.gui.units import convert_typed

    assert convert_typed(number, typed, field) == pytest.approx(value, rel=1e-15, abs=0.0)


def test_exact_factors_give_the_shortest_text():
    """The value a field shows is the shortest text of the float: an exact
    factor must not leave a rounding tail."""
    from spacemissionstudio.gui.units import convert_typed

    assert repr(convert_typed("3", "ft", "m")) == "0.9144"
    assert repr(convert_typed("12", "mm", "m")) == "0.012"
    assert repr(convert_typed("10", "RPM", "°/s")) == "60.0"


@pytest.mark.parametrize("number, typed, field, message, still_typing", [
    ("12", "kg", "m", "kg is a unit of mass, not of length: type 12 in m, or in mm, cm, km, in or ft", False),
    ("12", "qq", "m", "qq is not a unit this field knows: type 12 in m, or in mm, cm, km, in or ft", False),
    ("3", "f", "m", "f is not a unit this field knows: type 3 in m, or in mm, cm, km, in or ft", True),
    ("5", "mm", "", "this field takes a number without a unit: type 5 without mm", False),
    ("4", "mm", "px", "this field takes px only: type 4 without mm", False),
    ("3", "f", "°C", "f is not a unit of temperature: type 3 in °C, or in K, °F", True),
    ("20", "°C", "m", "°C is a unit of temperature, not of length: type 20 in m", False),
])
def test_a_unit_the_field_cannot_take_is_refused_with_a_message(number, typed, field, message, still_typing):
    """The message names what was typed and the units the field takes."""
    from spacemissionstudio.gui.units import UnitProblem, convert_typed

    with pytest.raises(UnitProblem) as problem:
        convert_typed(number, typed, field)
    assert str(problem.value) == message
    assert problem.value.still_typing is still_typing


def test_a_single_letter_is_not_read_in_another_case():
    """"k" on the way to "km" is not read as kelvin, "T" stays tesla: only
    names of two letters or more are read in another letter case."""
    from spacemissionstudio.gui.units import UnitProblem, convert_typed

    with pytest.raises(UnitProblem):
        convert_typed("12", "k", "m")
    assert convert_typed("12", "KM", "m") == 12000.0


# -- the number fields --------------------------------------------------------------------------------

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
    """A form as the 3D model editor makes it: a length in m (0.001 to 1000 m,
    the editor's _spin), an angle in °, a temperature in °C and a count in ms."""
    from PySide6.QtWidgets import QFormLayout, QLineEdit, QWidget

    from spacemissionstudio.gui.widgets import NumberField, SpinBox, precise_spin

    page = QWidget()
    layout = QFormLayout(page)
    page.length = precise_spin(0.001, 1000.0, 0.03, decimals=3, step=0.1, suffix="m")  # [m]
    page.angle = NumberField("deg", 0.0, 180.0, decimals=4, value=97.59)  # [deg]
    page.temperature = NumberField("degC", -100.0, 200.0, value=20.0)  # [degC]
    page.period = SpinBox()
    page.period.setRange(0, 100000)
    page.period.setSuffix(" ms")
    page.other = QLineEdit()
    for label, widget in (("Length", page.length), ("Angle", page.angle), ("Temperature", page.temperature),
                          ("Period", page.period), ("Other", page.other)):
        layout.addRow(label, widget)
    qtbot.addWidget(page)
    page.show()
    return page


@pytest.mark.parametrize("enter", [True, False], ids=["enter", "focus-out"])
def test_12_mm_in_a_length_field_is_0_012_m(qtbot, form, enter):
    """The review's case: "12 mm" in a metre field gave 12 m (1000 times too
    large). Now it is 0.012 m, and the field shows it in m."""
    _type(qtbot, form.length, "12 mm", enter=enter)
    form.other.setFocus()
    assert form.length.value() == 0.012  # [m]
    assert form.length.text() == "0.012 m"
    assert form.length.typed_problem() is None


@pytest.mark.parametrize("box, text, value, shown", [
    ("length", "3 ft", 0.9144, "0.9144 m"), ("length", "25 cm", 0.25, "0.250 m"),
    ("length", "0.5 m", 0.5, "0.500 m"), ("length", "0.5", 0.5, "0.500 m"),
    ("angle", "1 rad", math.degrees(1.0), f"{math.degrees(1.0)!r}°"), ("angle", "45°", 45.0, "45.0000°"),
    ("angle", "45 deg", 45.0, "45.0000°"), ("temperature", "300 K", 26.85, "26.85 °C"),
    ("period", "2 s", 2000, "2000 ms"), ("period", "1.5 min", 90000, "90000 ms"), ("period", "15", 15, "15 ms"),
])
def test_a_typed_unit_is_converted_and_shown_in_the_fields_unit(qtbot, form, box, text, value, shown):
    """Lengths, angles, temperatures (with their own zero) and whole numbers."""
    field = getattr(form, box)
    _type(qtbot, field, text)
    assert field.value() == pytest.approx(value, rel=1e-15)
    assert field.text() == shown
    assert field.typed_problem() is None


@pytest.mark.parametrize("enter", [True, False], ids=["enter", "focus-out"])
def test_a_unit_the_field_cannot_take_is_kept_and_marked(qtbot, form, enter):
    """"12 kg" in a length field: the keys were refused one by one and 12 m
    was taken. Now the box shows "12 kg" (not "12 kg m"), keeps the value it
    had and says why, as an error the Problems list shows."""
    from spacemissionstudio.gui.feedback import field_error_text
    from spacemissionstudio.gui.widgets import typed_problem_boxes

    _type(qtbot, form.length, "12 kg", enter=enter)
    form.other.setFocus()
    assert form.length.value() == 0.03  # [m] the value before the edit
    assert form.length.text() == "12 kg"
    message = "kg is a unit of mass, not of length: type 12 in m, or in mm, cm, km, in or ft"
    assert form.length.typed_problem() == message
    assert field_error_text(form.length) == message and form.length.property("state") == "error"
    assert typed_problem_boxes(form) == [form.length]
    assert form.length.suffix() == " m"  # the field's unit, while the text hides it

    _type(qtbot, form.length, "12 mm")  # corrected: taken, the mark goes
    assert form.length.value() == 0.012 and form.length.text() == "0.012 m"  # [m]
    assert form.length.typed_problem() is None and field_error_text(form.length) == ""


def test_the_mark_waits_while_a_unit_is_still_being_typed(qtbot, form):
    """"3 f" on the way to "3 ft" is not marked yet; left as it is, it is."""
    from spacemissionstudio.gui.feedback import field_error_text

    _type(qtbot, form.length, "3 f", enter=False)
    assert form.length.typed_problem() is not None and field_error_text(form.length) == ""
    assert form.length.value() == 0.03  # [m] not 3 m
    qtbot.keyClicks(form.length, "t")
    assert form.length.typed_problem() is None and form.length.value() == 0.9144  # [m]
    _type(qtbot, form.length, "3 f")
    assert field_error_text(form.length) == form.length.typed_problem()
    assert form.length.text() == "3 f"


def test_a_converted_value_out_of_range_is_kept_and_marked(qtbot, form):
    """"2000 mm" in a field of 0.001 to 1000 m is 2 m: taken. "2 km" is
    2000 m, outside the range: held as typed and marked (HF-03), with the
    value in the field's unit."""
    _type(qtbot, form.length, "2000 mm")
    assert form.length.value() == 2.0 and form.length.typed_problem() is None  # [m]
    _type(qtbot, form.length, "2 km")
    assert form.length.value() == 2000.0  # [m] held as typed
    assert form.length.text() == "2 km"
    assert form.length.typed_problem() == "2 km (2000 m) is outside this field's range (0.001 to 1000)"


def test_an_ambiguous_comma_is_still_refused_with_a_unit(qtbot, form):
    """HF-04 is kept: "6,928 mm" is 6928 mm or 6.928 mm, so it is not read."""
    _type(qtbot, form.length, "6,928 mm")
    assert form.length.value() == 0.03  # [m]
    assert form.length.typed_problem().startswith("6,928 can be read as 6928 or 6.928")
    _type(qtbot, form.length, "6,5 mm")
    assert form.length.value() == 0.0065 and form.length.typed_problem() is None  # [m]


def test_a_whole_number_field_refuses_a_part_of_its_unit(qtbot, form):
    """"0.5 ms" in a field of whole ms: refused with a message, never rounded."""
    _type(qtbot, form.period, "0.5 ms")
    assert form.period.value() == 0  # the value before the edit
    assert form.period.typed_problem() == ("0.5 is not a whole number: this field takes whole numbers of ms, "
                                           "or a number with another unit (\"1.5 min\")")


def test_setting_a_value_after_a_held_unit_shows_the_fields_unit_again(qtbot, form):
    """A value set from the scenario ends a held "12 kg" and brings back " m"."""
    _type(qtbot, form.length, "12 kg")
    form.length.setValue(0.5)  # [m]
    assert form.length.typed_problem() is None
    assert form.length.text() == "0.500 m"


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


def test_a_semi_major_axis_typed_in_metres_reaches_the_scenario_in_km(qtbot, window):
    """In the Scenario Editor: 6928000 m typed into the semi-major axis (km)
    is 6928 km in the scenario; "6928 kg" is an error that stops Run."""
    editor = window.scenario_editor
    editor.show_spacecraft(0)
    orbit = editor._spacecraft_nodes[0].form.orbit_widget
    _type(qtbot, orbit.sma_km, "6928000 m")
    editor.flush_forms()
    editor.revalidate()
    assert editor._draft_scenario().spacecraft[0].orbit.semi_major_axis_km == 6928.0  # [km]
    assert not [text for severity, text in editor.problems if severity == "error"]

    _type(qtbot, orbit.sma_km, "6928 kg")
    editor.flush_forms()
    editor.revalidate()
    errors = [text for severity, text in editor.problems if severity == "error"]
    assert any("kg is a unit of mass, not of length" in text for text in errors), errors
    assert window._run_blocker()
