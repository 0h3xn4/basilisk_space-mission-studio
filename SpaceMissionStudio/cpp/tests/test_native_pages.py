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
"""The C++ pages (``cpp/pages``) in today's window: each shows, takes and
gives back what the Python section does that it replaces, for every
spacecraft of every template. ``SMS_PAGES_LIBRARY`` names the library (see
``../README.md``)."""

import copy
import random
from dataclasses import asdict, replace
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGroupBox, QLabel, QLineEdit, QListWidget, QPlainTextEdit,
    QPushButton, QStyleOptionViewItem, QTableWidget, QVBoxLayout, QWidget,
)
from shiboken6 import Shiboken

from spacemissionstudio.engine import spaceweather
from spacemissionstudio.gui.environment_native_page import _NAMED
from spacemissionstudio.gui.ground_station_editor import GroundStationEditorDialog
from spacemissionstudio.gui.load_scenario_widget import TEMPLATES_DIR
from spacemissionstudio.gui import contact_editor, docking_editor, field_paths, link_editor, mission_sequence_editor, monte_carlo_editor, native_pages, solve_editor, sweep_editor, units
from spacemissionstudio.gui.attitude_timeline_editor import AttitudeTimelineEditor
from spacemissionstudio.gui.model_editor_dialog import ModelEditorDialog
from spacemissionstudio.gui.param_form import ParamForm
from spacemissionstudio.gui.propagation_setup_dialog import PropagationSetupDialog
from spacemissionstudio.gui.spacecraft_editor import SpacecraftEditorDialog
from spacemissionstudio.gui.spacecraft_native_pages import _PAGES
from spacemissionstudio.gui.theme import apply_theme
from spacemissionstudio.gui.widgets import finish_form
from spacemissionstudio.schema import load_scenario
from spacemissionstudio.schema.base import ScenarioValidationError
from spacemissionstudio.schema.command import SUPPORTED_COMMAND_KINDS, Command
from spacemissionstudio.schema.contact import ContactStudyConfig
from spacemissionstudio.schema.docking import ApproachConfig, DockingConfig
from spacemissionstudio.schema.scenario import (
    DISPERSION_KINDS_BY_QUANTITY, DISPERSION_QUANTITIES, ORBIT_ELEMENT_SPREAD_KEYS, DispersionConfig, FacePropertyConfig, FacetConfig,
    GravityConfig, GroundStationConfig, ModelGroupConfig, ModelMeshConfig, ModelPartConfig, MonteCarloOutcomeConfig,
    MonteCarloRequirementConfig, OrbitIC, RoeTargetConfig, SimSettings, SpacecraftModelConfig, SpaceWeatherConfig,
)
from spacemissionstudio.schema.solve import SolveGoalConfig, SolveVariableConfig
from spacemissionstudio.schema.sweep import SWEEPABLE_VALUES, SweepVariableConfig

_TEMPLATES = sorted(TEMPLATES_DIR.glob("*.json"))
# What may differ, by the field (its attribute in the form, without an index):
_ALLOWED = {
    "rf_boresight_check": {"max_width"},  # it stands in the label column, whose width differs
    "ct_frame_combo": {"items"},  # the entries are the same; those of the C++ list also carry the value
    # Python shows the tip of these rows on the row, C++ on each number of it.
    "on_camera_mrp_spins": {"tip"}, "ln_camera_mrp_spins": {"tip"}, "roe_tolerance_spins": {"tip"},
    "sso_ltan_hour": {"font", "height"},  # the font of text in Python, of a number in C++
    "anomaly_type_combo": {"max_width"}, "element_frame_row_label": {"max_width"},  # in the label column too
    # Off, the design shows what the gains in force give, from which it starts; in Python it shows that once it is on.
    "gd_natural_frequency_hz": {"value", "text"}, "gd_damping_ratio": {"value", "text"},
    # The error table had the font of text; in C++ it has the one of every other number.
    "nav_spins": {"font", "height"}, "nav_seed": {"font", "height"}, "nav_blinded_drift": {"font", "height"},
}
# Helpers of the Python sections, not fields, and what test_the_gains_do_what_the_python_ones_do compares.
_ONLY_IN_PYTHON = {"_cp_body", "_pk_form", "fsw_param_form", "control_param_form", "control_legend",
                   "gain_response_table", "gain_response_notes"}


@pytest.fixture(autouse=True)
def _library():
    assert native_pages.library() is not None, "SMS_PAGES_LIBRARY names no library that fits"


@pytest.fixture
def editor(qtbot, qapp, monkeypatch):
    """``editor(native, spacecraft, ...)``: a shown spacecraft form, its sections made in C++ or in Python."""
    apply_theme(qapp, "light")
    library = native_pages.library

    def make(native: bool, spacecraft=None, **offers) -> SpacecraftEditorDialog:
        monkeypatch.setattr(native_pages, "library", library if native else lambda: None)
        form = SpacecraftEditorDialog(config=spacecraft, **offers)
        qtbot.addWidget(form)
        form.build_sections()
        form.show()
        monkeypatch.setattr(native_pages, "library", library)
        assert bool(form.findChildren(native_pages.NativePage)) == native
        for tab in range(form.tabs.count()):
            form.tabs.setCurrentIndex(tab)
        qapp.processEvents()
        return form

    return make


def _fields(form) -> dict[str, QWidget]:
    """The fields of ``form`` by the name of its attribute, those of its orbit too."""
    if hasattr(form, "orbit_widget"):
        found = _fields(form.orbit_widget)
    else:
        return {name: value for name, value in vars(form).items() if isinstance(value, QWidget) and name != "stack"}
    for name, value in vars(form).items():
        if isinstance(value, QWidget):
            found[name] = value
        elif isinstance(value, (list, tuple)) and value and all(isinstance(each, QWidget) for each in value):
            found |= {f"{name}[{at}]": each for at, each in enumerate(value)}
    for channel, pair in form.nav_spins.items():
        found |= {f"nav_spins[{channel}][{at}]": each for at, each in enumerate(pair)}
    return found


def _label(field: QWidget) -> tuple | None:
    """The label of the form row that holds ``field``: with its unit, as shown, whether it is shown."""
    window = field.window()
    while field is not None and field is not window:
        parent = field.parentWidget()
        for layout in parent.findChildren(QFormLayout) if parent is not None else []:
            label = layout.labelForField(field)
            if isinstance(label, (QLabel, QCheckBox)):
                return label.text(), label.isVisibleTo(window)
        field = parent
    return None


def _shown(field: QWidget) -> dict:
    """What a user can see of ``field`` and do with it."""
    seen = {"enabled": field.isEnabled(), "visible": field.isVisibleTo(field.window()),
            "tip": field.toolTip(), "max_width": field.maximumWidth()}
    if isinstance(field, QAbstractSpinBox):
        seen |= {"value": field.value(), "minimum": field.minimum(), "maximum": field.maximum(),
                 "step": field.singleStep(), "suffix": field.suffix(), "prefix": field.prefix(), "text": field.text(),
                 "special": field.specialValueText(), "height": field.sizeHint().height(), "font": field.font().toString()}
    if isinstance(field, QComboBox):
        seen |= {"items": [(field.itemText(at), field.itemData(at)) for at in range(field.count())],
                 "current": field.currentIndex()}
    if isinstance(field, (QCheckBox, QLabel)):
        seen["text"] = field.text()
    if isinstance(field, QCheckBox) or (isinstance(field, QGroupBox) and field.isCheckable()):
        seen["ticked"] = field.isChecked()
    if hasattr(field, "to_list") and hasattr(field, "table"):
        seen |= _table(field.table) | {"buttons": [f"{each.text()}|{each.toolTip()}" for each in field.findChildren(QPushButton)]}
    if hasattr(field, "set_values"):
        seen |= {"rows": list(zip(field.labels(), field.values())), "boxes": [box.text() for box in field.boxes()]}
    if isinstance(field, QGroupBox):
        seen["title"] = field.title()
    else:
        seen["label"] = _label(field)
    return seen


def _table(table: QTableWidget) -> dict:
    """The headings, cells, tip and look of ``table``."""
    columns, rows = range(table.columnCount()), range(table.rowCount())
    return {"headings": [table.horizontalHeaderItem(column).text() for column in columns],
            "cells": [[table.item(row, column).text() for column in columns] for row in rows],
            "aligned": [[int(table.item(row, column).textAlignment()) for column in columns] for row in rows],
            "table tip": table.toolTip(), "row height": table.verticalHeader().defaultSectionSize(),
            "grid": table.showGrid()}


def _differences(python: SpacecraftEditorDialog, native: SpacecraftEditorDialog) -> list[str]:
    ours, theirs = _fields(native), _fields(python)
    found = [f"{name}: missing" for name in theirs if name not in ours and name not in _ONLY_IN_PYTHON]
    for name in theirs.keys() & ours.keys():
        shown = _shown(ours[name])
        found += [f"{name} {what}: {value!r} in Python, {shown[what]!r} in C++"
                  for what, value in _shown(theirs[name]).items()
                  if value != shown[what] and what not in _ALLOWED.get(name.split("[")[0], ())]
    return found


@pytest.mark.parametrize("mode", ["full_attitude", "orbit_only"])
def test_a_new_spacecraft_looks_as_before(editor, mode):
    """The pages of a new spacecraft: the same fields, labels, units, ranges, tips and values, and the same record."""
    offers = {"other_spacecraft_names": ["chief"], "ground_station_names": ["Svalbard"], "simulation_mode": mode}
    python, native = editor(False, **offers), editor(True, **offers)
    assert _differences(python, native) == []
    assert python.to_dataclass() == native.to_dataclass()


@pytest.mark.parametrize("path", _TEMPLATES, ids=[path.name[:2] for path in _TEMPLATES])
def test_a_templates_spacecraft_look_as_before(editor, path):
    """The same for the spacecraft of a template, which also comes back unchanged."""
    scenario = load_scenario(path)
    for spacecraft in scenario.spacecraft[:2]:
        offers = {"other_spacecraft_names": [each.name for each in scenario.spacecraft if each is not spacecraft],
                  "ground_station_names": [each.name for each in scenario.ground_stations],
                  "simulation_mode": scenario.simulation_mode}
        python, native = editor(False, spacecraft, **offers), editor(True, spacecraft, **offers)
        assert _differences(python, native) == []
        assert python.to_dataclass() == native.to_dataclass()


def _texts(widget: QWidget) -> list[str]:
    """Every label and button in ``widget`` with its tip."""
    return sorted(f"{each.text()}|{each.toolTip()}" for each in widget.findChildren(QWidget)
                  if isinstance(each, (QLabel, QPushButton)))


@pytest.mark.parametrize("orbit", [
    OrbitIC(type="classical_elements", semi_major_axis_km=26600.0, eccentricity=0.7, inclination_deg=63.4, raan_deg=10.0,
            arg_periapsis_deg=270.0, anomaly_type="mean", mean_anomaly_deg=12.5),
    OrbitIC(type="cartesian", position_km=[7000.0, -1.25, 3.0], velocity_km_s=[0.1, 7.5, -0.2]),
    OrbitIC(type="tle", tle_line1="1 25544U 98067A", tle_line2="2 25544  51.6400"),
    OrbitIC(type="libration_point", libration_system="earth_moon", libration_point="L2", libration_family="lissajous",
            libration_branch="north", libration_amplitude_km=9000.0, libration_phase_deg=30.0,
            libration_y_amplitude_km=8000.0, libration_z_phase_deg=60.0),
], ids=lambda orbit: orbit.type)
def test_each_type_of_orbit_looks_as_before(editor, orbit):
    """The four types of an orbit: the same fields and texts, and the same orbit back."""
    spacecraft = load_scenario(_TEMPLATES[0]).spacecraft[0]
    spacecraft.orbit = orbit
    python, native = editor(False, spacecraft), editor(True, spacecraft)
    assert _differences(python, native) == []
    assert _texts(native.orbit_widget) == _texts(python.orbit_widget)
    assert native.orbit_widget.to_dataclass() == orbit


def _all_specs() -> dict[str, list]:
    """The parameters of every kind of sensor and actuator, of every mode, and of the control law."""
    from spacemissionstudio.gui.sensor_actuator_editor import _KIND_PARAM_SPECS
    from spacemissionstudio.gui.pointing_modes import GAIN_PARAMS, MODE_PARAMS

    return {**{f"device {kind}": specs for kind, specs in _KIND_PARAM_SPECS.items()},
            **{f"mode {mode}": specs for mode, specs in MODE_PARAMS.items()}, "control": GAIN_PARAMS}


def test_the_rows_of_parameters_look_as_before(qtbot, qapp, monkeypatch):
    """Every kind's parameters, given and left out: the same rows, and the same parameters back."""
    apply_theme(qapp, "light")
    library, wrong = native_pages.library, []
    for title, specs in _all_specs().items():
        for params in ({}, {spec.key: spec.example for spec in specs}):
            forms = []
            for native in (False, True):
                monkeypatch.setattr(native_pages, "library", library if native else lambda: None)
                form = ParamForm(path="params")
                qtbot.addWidget(form)
                form.set_specs(specs, params, options={"target_ground_station": (["Svalbard"], True)})
                finish_form(form)
                form.show()
                forms.append(form)
            python, native = forms
            assert python.fields.keys() == native.fields.keys() and python.params() == native.params()
            assert sorted(map(repr, native.params().values())) == sorted(map(repr, python.params().values()))
            for key, (_spec, include, field) in python.fields.items():
                pairs = [(key, field, native.widget(key)), *zip([f"{key}[]"] * 3, python.vector_boxes.get(key, ()),
                                                                native.vector_boxes.get(key, ()))]
                if include is not None:
                    pairs.append((f"{key}?", include, native.include_box(key)))
                for name, ours, theirs in pairs:
                    old, new = _shown(ours), _shown(theirs)
                    wrong += [f"{title}: {name} {what}: {old[what]!r} in Python, {new[what]!r} in C++"
                              for what in old if old[what] != new[what] and (what != "max_width" or "?" not in name)]
    assert wrong == []


def test_a_parameter_left_out_is_told(qtbot):
    """The tick of an optional parameter takes its value into the record; without it, the key goes."""
    page = native_pages.NativePage("params", {"params": [
        {"key": "noise", "text": "Noise", "unit": "arcsec", "kind": "number", "required": False, "example": 4.0},
        {"key": "axis", "text": "Axis", "kind": "vector", "required": False, "normalizable": True, "example": [0, 0, 1]}]})
    qtbot.addWidget(page)
    page.load({"noise": 7.5})
    told = []
    page.edited.connect(lambda path, value: told.append((path, value)))
    page.field("axis?").setChecked(True)
    page.field("noise?").setChecked(False)
    assert told == [("axis", [0, 0, 1]), ("noise", None)] and page.record() == {"axis": [0, 0, 1]}


def test_an_anomaly_is_told_as_the_field_that_its_type_names(qtbot):
    """The box beside the anomaly's type writes the true or the mean anomaly, and empties the other."""
    page = native_pages.NativePage("orbit")
    qtbot.addWidget(page)
    page.load({"type": "classical_elements", "anomaly_type": "mean", "mean_anomaly_deg": 20.0})
    told = []
    page.edited.connect(lambda path, value: told.append((path, value)))
    box = page.field("mean_anomaly_deg")
    assert box.value() == 20.0
    box.setValue(30.0)
    page.field("anomaly_type").setCurrentIndex(0)
    assert told == [("mean_anomaly_deg", 30.0), ("anomaly_type", "true"), ("true_anomaly_deg", 30.0),
                    ("mean_anomaly_deg", None)]


@pytest.mark.parametrize("name", sorted({"orbit", *(f"scenario.{page}" for page in (
    "contact", "dispersion", "docking", "environment", "ground_station", "link", "mission_step", "outcome", "requirement", "solve_goal", "solve_variable",
    "sweep_variable")), *(name for name, _fields_ in _PAGES.values())}))
def test_a_page_ends_with_all_its_fields(qtbot, qapp, name):
    """No object of PySide6 outlives the C++ widget that it is for, and no
    part of the page is shown as a window of its own before it is in the page."""
    class Windows(QObject):
        shown = []

        def eventFilter(self, widget, event) -> bool:  # noqa: N802 -- Qt API name
            if event.type() == QEvent.Type.Show and isinstance(widget, QWidget) and widget.isWindow():
                self.shown.append(f"{type(widget).__name__} {widget.objectName()} {getattr(widget, 'text', str)()}")
            return False

    windows = Windows()
    qapp.installEventFilter(windows)
    page = native_pages.NativePage(name)
    page.load({})
    qapp.removeEventFilter(windows)
    assert windows.shown == []
    fields = [page.field(path) for path in page.paths()]
    children = page.form.findChildren(QWidget)
    assert fields and all(Shiboken.isValid(each) for each in [*fields, *children])
    Shiboken.delete(page)
    assert not any(Shiboken.isValid(each) for each in [*fields, *children])


def test_a_change_by_the_user_is_told_with_its_path(qtbot):
    """Typing a number tells its path and value once, as the app's own change does not; a unit is read as in Python."""
    page = native_pages.NativePage("spacecraft.power")
    qtbot.addWidget(page)
    page.load({"power": {"panel_area_m2": 1.0}})
    page.show()
    told = []
    page.edited.connect(lambda path, value: told.append((path, value)))
    field = page.field("power.panel_area_m2")
    page.set("power.panel_area_m2", 2.0)
    assert field.value() == 2.0 and told == []
    field.selectAll()
    qtbot.keyClicks(field, "5000 cm^2")
    field.editingFinished.emit()
    assert field.value() == 0.5 and told[-1] == ("power.panel_area_m2", 0.5)
    assert page.record()["power"]["panel_area_m2"] == 0.5


def test_a_widget_of_the_app_takes_its_place_in_a_page(qtbot):
    """put() shows a Python widget where the page keeps a place for it, and the page keeps it alive."""
    page = native_pages.NativePage("spacecraft.power")
    qtbot.addWidget(page)
    table = QWidget()
    QVBoxLayout(table).addWidget(QLabel("mine"))
    page.put("simulation_mode", table)
    page.load({"solar_arrays": [], "power": None})
    assert table.window() is page and page.field("simulation_mode") is table


_TABLES = ("facet_table", "solar_array_table", "slosh_table", "rf_gain_table", "dh_instruments", "roe_targets",
           "hinged_segment_table", "sliding_segment_table")


@pytest.mark.parametrize("name", _TABLES)
def test_a_table_takes_what_the_python_one_takes(editor, name):
    """Added and removed rows, and every kind of text typed in every column, give the same entries or the same problem."""
    choose = random.Random(3)
    tables = [getattr(editor(native, other_spacecraft_names=["chief"]), name) for native in (False, True)]
    typed = ["", " 7 ", "1e-3", "-0.25", "12 m", "0,5", "1,500", "1, 2, 3", "1, 2", "yes", "NO", "Sun tracking", "sun_tracking",
             "pendulum", "it's", 'a "b"', "\\", "1234567.891", "facet-2", "housekeeping", "10: 30; 120: -5.5", "10: 30;", "10, 30", "1, 0, 0, 0, 2, 0, 0, 0, 3",
             "1, 0.5, 0, 0.5, 2, 0, 0, 0, 3"]

    def outcome(widget):
        try:
            return widget.to_list()
        except ValueError as problem:
            return str(problem)

    problems = 0
    for _ in range(150):
        action = choose.random()
        rows = tables[0].table.rowCount()
        cell = (choose.randrange(rows), choose.randrange(tables[0].table.columnCount())) if rows else (0, 0)
        text = choose.choice(typed)
        kept = tables[0].table.item(*cell).text() if rows else ""
        for widget in tables:
            if rows == 0 or action < 0.1:
                widget.add_button.click()
            elif action < 0.2:
                widget.table.setCurrentCell(*cell)
                widget.remove_button.click()
            else:
                widget.table.item(*cell).setText(text)
        assert _table(tables[0].table)["cells"] == _table(tables[1].table)["cells"]
        python, native = (outcome(widget) for widget in tables)
        assert python == native
        problems += isinstance(python, str)
        if isinstance(python, str):  # one problem at a time
            for widget in tables:
                widget.table.item(*cell).setText(kept)
    assert problems > 10


def test_a_table_tells_each_change(qtbot):
    """The page's record follows the table; while a cell does not read, the page tells the change and keeps the last list."""
    page = native_pages.NativePage("spacecraft.power")
    qtbot.addWidget(page)
    page.load({"solar_arrays": [], "slosh": [], "power": None})
    slosh = page.list("slosh")
    told = []
    page.edited.connect(lambda path, value: told.append((path, len(value))))
    slosh.add_button.click()
    slosh.table.item(0, 2).setText("2.5")
    assert page.record()["slosh"][0]["mass_kg"] == 2.5
    slosh.table.item(0, 2).setText("heavy")
    slosh.remove_button.click()
    assert told == [("slosh", 1)] * 3 + [("slosh", 0)] and page.record()["slosh"] == []


def test_a_loaded_number_keeps_every_digit(qtbot):
    """A cell shows six digits; the entry has all of them until the user changes that cell."""
    page = native_pages.NativePage("spacecraft.power")
    qtbot.addWidget(page)
    page.load({"solar_arrays": [], "power": None, "slosh": []})
    slosh = page.list("slosh")
    slosh.add_button.click()
    entry = slosh.to_list()[0] | {"mass_kg": 1.23456789, "axis_b": [0.123456789, 0.0, 0.9923]}
    slosh.from_list([entry])
    assert slosh.table.item(0, 2).text() == "1.23457" and slosh.to_list() == [entry]
    slosh.table.item(0, 2).setText("1.3")
    assert slosh.to_list() == [entry | {"mass_kg": 1.3}]


def test_the_box_generator_gives_the_same_facets(qtbot, qapp):
    """"Box + solar array..." fills the table with what ``engine.facets.box_facets`` gives, and refuses a zero normal."""
    from spacemissionstudio.engine.facets import box_facets

    page = native_pages.NativePage("spacecraft.mass")
    qtbot.addWidget(page)
    page.load({"facets": []})
    page.show()
    facets = page.list("facets", FacetConfig)

    def fill(*values) -> QDialog:
        facets.box_button.click()
        dialog = qapp.activeModalWidget()
        boxes = [native_pages.number(box) for box in dialog.findChildren(QAbstractSpinBox)]
        assert len(boxes) == len(values)
        for box, value in zip(boxes, values):
            box.setValue(value)
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
        return dialog

    fill(1.2, 0.7, 1.55, 2.5, 0.0, 1.0, 0.5, 0.1, 0.9, 0.75)
    assert facets.to_list() == box_facets((1.2, 0.7, 1.55), 2.5, (0.0, 1.0, 0.5), (0.1, 0.9, 0.75))
    dialog = fill(1.0, 1.0, 1.0, 2.5, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    assert dialog.isVisible() and any(label.isVisible() and "must not be zero" in label.text() for label in dialog.findChildren(QLabel))
    dialog.reject()
    assert len(facets.to_list()) == 8


def test_the_safe_formation_is_the_engines(qtbot):
    """The helper adds what ``engine.roe.safe_formation`` gives, and the note has the engine's closest approach."""
    from spacemissionstudio.engine.roe import min_radial_normal_separation, safe_formation

    page = native_pages.NativePage("spacecraft.propulsion", {"otherSpacecraft": ["chief"]})
    qtbot.addWidget(page)
    page.load({"roe_formation": {"targets": [{"start_day": 0.0, "roe_m": [0.0] * 6}]}})
    targets = page.list("roe_formation.targets", RoeTargetConfig)
    choose = random.Random(5)
    for _ in range(20):
        given = [round(choose.uniform(low, high), 1) for low, high in ((-3000, 3000), (0, 500), (0, 500), (-360, 360))]
        for field, value in zip((targets.safe_along_m, targets.safe_radial_m, targets.safe_cross_m, targets.safe_phase_deg), given):
            field.setValue(value)
        targets.safe_add_button.click()
        added = targets.to_list()[-1].roe_m
        assert added == pytest.approx(list(safe_formation(*given, 1.0)), abs=1e-9)
        assert f"approach {min_radial_normal_separation(added, 1.0):.1f} m" in targets.margin_label.text()


def _device_outcome(devices) -> list:
    return [(item.kind, item.name, item.params, [type(value) for value in item.params.values()], item.mount)
            for item in devices.to_list()]


def _elsewhere(label: QLabel) -> str:
    """What a form says of the parameters without a row; "" when there are none."""
    return "" if label.isHidden() else label.text()


@pytest.mark.parametrize("name", ["sensor_list", "actuator_list"])
def test_a_device_list_does_what_the_python_one_does(editor, qtbot, name):
    """The same clicks and typing in both forms give the same devices, rows and hints: add, remove, another kind, a taken
    or an empty name, a product's values, the template, an optional parameter and one that no row shows."""
    choose = random.Random(7)
    spacecraft = load_scenario(next(path for path in _TEMPLATES if path.name.startswith("07"))).spacecraft[0]
    for device in (*spacecraft.sensors, *spacecraft.actuators):
        device.params = {"other": 1.0, **device.params, "n": [2, 3.0]}
    lists = [getattr(editor(native, spacecraft), name) for native in (False, True)]
    assert _device_outcome(lists[0]) == _device_outcome(lists[1]) != []

    def everywhere(action):
        for devices in lists:
            action(devices)
            devices.inline.flush()

    kinds = lists[0].inline._build(0).kind_combo.count()
    for _ in range(120):
        action, number = choose.random(), choose.random()
        rows = lists[0].list_widget.count()
        if rows == 0 or action < 0.12:
            everywhere(lambda devices: devices.add_button.click())
        elif action < 0.2:
            everywhere(lambda devices: devices.remove_button.click())
        elif action < 0.4 or lists[0].inline.form is None:
            everywhere(lambda devices: devices.list_widget.setCurrentRow(int(number * rows)))
        elif action < 0.55:
            everywhere(lambda devices: devices.inline.form.kind_combo.setCurrentIndex(int(number * kinds)))
        elif action < 0.7:
            text = choose.choice(["", "wheel", "it's", " x ", lists[0].to_list()[0].name])
            everywhere(lambda devices: devices.inline.form.name_edit.setText(text))
        elif action < 0.85:
            everywhere(lambda devices: devices.inline.form.catalog_combo.setCurrentIndex(
                min(1 + int(number * 3), devices.inline.form.catalog_combo.count() - 1)))
            everywhere(lambda devices: devices.inline.form.apply_catalog_button.click())
        else:
            everywhere(lambda devices: devices.inline.form.reset_template_button.click())
        python, native = lists
        assert _device_outcome(python) == _device_outcome(native)
        assert [python.list_widget.item(row).text() for row in range(python.list_widget.count())] == [
            native.list_widget.item(row).text() for row in range(native.list_widget.count())]
        assert (python.inline.form is None) == (native.inline.form is None)
        if python.inline.form is not None:
            forms = python.inline.form, native.inline.form
            assert forms[0].kind_combo.currentData() == forms[1].kind_combo.currentData()
            assert forms[0].hint_label.text() == forms[1].hint_label.text()
            assert forms[0].reset_template_button.isHidden() == forms[1].reset_template_button.isHidden()
            assert _elsewhere(forms[0].param_form.elsewhere_label) == _elsewhere(forms[1].elsewhere_label)
            assert [forms[0].catalog_combo.itemText(at) for at in range(forms[0].catalog_combo.count())] == [
                forms[1].catalog_combo.itemText(at) for at in range(forms[1].catalog_combo.count())]


class _TimelineFields:
    """The fields of the selected entry of an attitude timeline, by their paths in the entry."""

    def __init__(self, editor: QWidget) -> None:
        self._editor = editor
        self._python = isinstance(editor, AttitudeTimelineEditor)

    def __getitem__(self, path: str) -> QWidget:
        if not self._python:
            target, _, part = path.partition("_target.")
            if part:
                field = field_paths.find(self._editor, f"{target}_target")
                return (field.findChild(QComboBox, f"{part}_combo") if part != "vector_n[1]"
                        else native_pages.number(field.findChildren(QAbstractSpinBox)[1]))
            field = field_paths.find(self._editor, path)
            return native_pages.number(field) if native_pages.is_number(field) else field
        target, _, part = path.partition("_target.")
        if part:
            row = getattr(self._editor, f"{target}_target")
            return {"kind": row.kind_combo, "name": row.name_combo, "vector_n[1]": row.vector_row.boxes[1]}[part]
        return {"name": self._editor.name_edit, "start": self._editor.start_combo, "time_s": self._editor.time_box,
                "ground_station": self._editor.station_combo,
                "primary_axis_b[0]": self._editor.primary_axis.boxes[0]}[path]


def test_the_attitude_timeline_does_what_the_python_one_does(editor):
    """The same clicks and choices in both editors give the same entries, table and buttons."""
    choose = random.Random(11)
    offers = {"other_spacecraft_names": ["chief", "other"], "ground_station_names": ["Svalbard", "Kiruna"]}
    timelines = [editor(native, load_scenario(_TEMPLATES[6]).spacecraft[0], **offers).timeline_editor
                 for native in (False, True)]
    fields = [_TimelineFields(timeline) for timeline in timelines]
    for timeline in timelines:
        timeline.setEnabled(True)
        timeline.ensure_entry()
    buttons = [[button for name in ("Add entry", "Remove", "Move up", "Move down")
                for button in timeline.findChildren(QPushButton) if button.text() == name] for timeline in timelines]
    for _ in range(200):
        action, number, name = choose.random(), choose.random(), choose.choice(["", "slew", " x "])
        for timeline, field, clicks in zip(timelines, fields, buttons):
            if action < 0.35:
                clicks[int(number * 4)].click()
            elif action < 0.45:
                timeline.table.selectRow(int(number * timeline.table.rowCount()))
            elif action < 0.5:
                field["name"].setText(name)
                field["name"].textEdited.emit(name)
            elif action < 0.6:
                field["time_s"].setValue(round(number * 1000.0, 1))
            elif action < 0.65:
                field["primary_axis_b[0]"].setValue(round(number - 0.5, 1))
            elif action < 0.7:
                field["secondary_target.vector_n[1]"].setValue(round(number, 2))
            else:
                path = ["start", "ground_station", "primary_target.kind", "secondary_target.kind", "primary_target.name",
                        "secondary_target.kind"][int((action - 0.7) / 0.3 * 6)]
                if path == "start" and not field["ground_station"].isEnabled() and timeline is timelines[0]:
                    field["ground_station"].setCurrentIndex(0)  # Python offers the station of the entry shown before
                if field[path].count():
                    field[path].setCurrentIndex(int(number * field[path].count()))
        python, native = timelines
        assert python.entries() == native.entries()
        assert _table(python.table) == _table(native.table)
        assert [button.isEnabled() for button in buttons[0]] == [button.isEnabled() for button in buttons[1]]
        for path in ("start", "ground_station", "time_s", "primary_target.kind", "secondary_target.name"):
            assert fields[0][path].isEnabled() == fields[1][path].isEnabled(), path
            assert fields[0][path].isHidden() == fields[1][path].isHidden(), path


def _set_gain(form, key: str, value: float | None) -> None:
    """The user ticks the gain ``key`` and types ``value``; None: unticks it."""
    form.include_box(key).setChecked(value is not None)
    if value is not None:
        form.widget(key).setValue(value)


def test_the_gains_do_what_the_python_ones_do(editor):
    """The same edits of the gains, their design and the inertia give the same gains, design, read-outs and locks."""
    choose = random.Random(5)
    forms = [editor(native, load_scenario(_TEMPLATES[6]).spacecraft[0]) for native in (False, True)]
    for form in forms:
        form.set_fsw_step_provider(lambda: 1.0)  # [s]
    for step in range(150):
        action, number, key = choose.random(), round(choose.uniform(0.001, 0.2), 4), choose.choice(["K", "P"])
        for form in forms:
            design = form.control_design_group
            if action < 0.15:
                design.setChecked(not design.isChecked())
            elif action < 0.3 and not design.isChecked():
                _set_gain(form.control_param_form, key, 100.0 * number if number > 0.05 else None)
            elif action < 0.4:
                _set_gain(form.control_param_form, "Ki", number if number > 0.05 else None)
            elif action < 0.7:
                [form.ixx, form.iyy, form.izz][int(1000 * number) % 3].setValue(500.0 * number)
            elif design.isChecked():
                if action < 0.8:
                    form.gd_natural_frequency_hz.setValue(number)
                elif action < 0.9:
                    form.gd_damping_ratio.setValue(round(5.0 * number, 3))
                else:
                    form.gd_inertia_axis_combo.setCurrentIndex(int(1000 * number) % 3)
        python, native = forms
        assert python.control_param_form.params() == native.control_param_form.params(), step
        assert python.control_design_group.to_config() == native.control_design_group.to_config(), step
        assert python.control_legend.rows == native.control_legend.rows
        assert python.gain_response_table.rows == native.gain_response_table.rows
        assert python.gain_response_notes.notes == native.gain_response_notes.rows
        if python.control_design_group.isChecked():
            assert python.control_design_group.gains_label.text() == native.control_design_group.gains_label.text()
        for name in ("K", "P", "Ki"):
            ticks = [form.control_param_form.include_box(name) for form in forms]
            assert ticks[0].isEnabled() == ticks[1].isEnabled(), name
            fields = [form.control_param_form.widget(name) for form in forms]
            if ticks[0].isChecked():  # else C++ shows at once what is applied, and lets nothing be typed
                assert (fields[0].text(), fields[0].isEnabled(), fields[0].toolTip()) == (
                    fields[1].text(), fields[1].isEnabled(), fields[1].toolTip()), name


def test_the_modes_keep_their_parameters_as_the_python_ones_do(editor):
    """Changing the pointing mode to and fro, its parameters and what is said of the others: the same in both forms."""
    choose = random.Random(8)
    spacecraft = load_scenario(_TEMPLATES[6]).spacecraft[0]
    spacecraft.fsw_params = {**spacecraft.fsw_params, "of_a_plugin": [1, 2.0], "whole": 3.0}
    forms = [editor(native, spacecraft, ground_station_names=["Svalbard", "Kiruna"]) for native in (False, True)]
    for step in range(120):
        action, number, name = choose.random(), choose.random(), choose.random()
        for form in forms:
            params = form.fsw_param_form
            keys = [key for key in params.fields if params.include_box(key) is not None]
            if action < 0.3:
                form.fsw_mode_combo.setCurrentIndex(int(number * form.fsw_mode_combo.count()))
            elif action < 0.35:
                form.fsw_reset_template_button.click()
            elif keys and action < 0.7:
                params.include_box(keys[int(name * len(keys))]).click()
            elif keys and isinstance(params.widget(keys[int(name * len(keys))]), QAbstractSpinBox):
                params.widget(keys[int(name * len(keys))]).setValue(round(100.0 * number, 1))
        python, native = forms
        wanted, given = python.fsw_param_form.params(), native.fsw_param_form.params()
        assert (wanted, list(wanted), [type(value) for value in wanted.values()]) == (
            given, list(given), [type(value) for value in given.values()]), step
        assert _elsewhere(python.fsw_param_form.elsewhere_label) == _elsewhere(native.fsw_param_form.elsewhere_label)
        assert python.fsw_reset_template_button.isHidden() == native.fsw_reset_template_button.isHidden()
        assert list(python.fsw_param_form.fields) == list(native.fsw_param_form.fields)
        assert python.fsw_hint_label.text() == native.fsw_hint_label.text()
        assert python.fsw_params_group.isHidden() == native.fsw_params_group.isHidden()
        assert python.timeline_editor.isEnabled() == native.timeline_editor.isEnabled()
        assert python.timeline_editor.entries() == native.timeline_editor.entries()


def test_the_propellant_budget_does_what_the_python_one_does(editor):
    """The same values in both forms give the same inputs of the budget, also where a value is that of the last run."""
    choose = random.Random(3)
    groups = [editor(native, load_scenario(_TEMPLATES[6]).spacecraft[0]).budget_group for native in (False, True)]
    for group in groups:
        group.setChecked(True)
    runs = ("in_plane_control_delta_v_m_s", "out_of_plane_control_delta_v_m_s", "formation_delta_v_m_s")
    assert groups[0].to_config() == groups[1].to_config()
    for name in groups[0].FIELD_WIDGETS:
        python, native = (group.field_widget(name) for group in groups)
        if name in runs:
            tick = next(box for box in groups[1].findChildren(QCheckBox)
                        if field_paths.path_of(box) == f"propellant_budget.{name}")
            python.from_run.click()
            tick.click()
            assert python.spin.isEnabled() == native.isEnabled(), name
            python = python.spin
        if isinstance(python, QCheckBox):
            python.click()
            native.click()
        elif isinstance(python, QComboBox):
            assert [python.itemText(k) for k in range(python.count())] == [
                native.itemText(k) for k in range(native.count())], name
            for combo in (python, native):
                combo.setCurrentIndex(2)
        else:
            assert (python.minimum(), python.maximum(), python.decimals()) == (
                native.minimum(), native.maximum(), native.decimals()), name
            value = round(choose.uniform(python.minimum(), min(python.maximum(), 50.0)), python.decimals())
            for field in (python, native):
                field.setValue(value)
        assert groups[0].to_config() == groups[1].to_config(), name


def test_mounts_and_devices_from_elsewhere_reach_the_native_list(editor):
    """The 3D model editor's mounts and the devices of an imported model go into the list, which keeps the selected one."""
    from spacemissionstudio.schema.scenario import MountConfig, SensorConfig

    spacecraft = load_scenario(next(path for path in _TEMPLATES if path.name.startswith("07"))).spacecraft[0]
    devices = editor(True, spacecraft).sensor_list
    told = []
    devices.changed.connect(lambda: told.append(len(devices.to_list())))
    first = devices.to_list()[0]
    devices.list_widget.setCurrentRow(0)
    mount = MountConfig(position_m=[0.1, 0.2, 0.3])
    devices.set_mounts({first.name: mount, "nothing": mount})
    assert devices.to_list()[0].mount == mount and devices.list_widget.currentRow() == 0
    devices.inline.form.name_edit.setText("renamed")
    assert devices.to_list()[0].name == "renamed" and devices.to_list()[0].mount == mount
    count = len(devices.to_list())
    devices.add_items([SensorConfig(kind="imu", name="imported", params={"gyro_noise_std_deg_s": 1.0})])
    assert devices.to_list()[-1].name == "imported" and told == [count, count, count + 1]


@pytest.fixture
def environments(qtbot, qapp, monkeypatch):
    """``environments(scenario)``: the page Environment in Python and in C++."""
    apply_theme(qapp, "light")
    library = native_pages.library

    def make(scenario) -> list[PropagationSetupDialog]:
        forms = []
        for native in (False, True):
            monkeypatch.setattr(native_pages, "library", library if native else lambda: None)
            forms.append(PropagationSetupDialog(scenario.gravity, scenario.sim_settings, scenario.space_weather))
            qtbot.addWidget(forms[-1])
            forms[-1].show()
            assert (forms[-1].findChild(native_pages.NativePage) is not None) == native
        monkeypatch.setattr(native_pages, "library", library)
        return forms

    return make


def _apart(ours: dict, theirs: dict) -> list[str]:
    """Where the two differ, those in C++ and in Python."""
    found = []
    for name, value in theirs.items():
        if isinstance(value, dict):
            found += [f"{name} {each}" for each in _apart(ours[name], value)]
        elif ours.get(name) != value:
            found.append(f"{name}: {value!r} in Python, {ours.get(name)!r} in C++")
    return found


def _environment(form: PropagationSetupDialog) -> dict:
    """What ``form`` shows and gives back."""
    bodies = [form.third_body_list.item(row) for row in range(form.third_body_list.count())]
    named = [*form._FIELD_WIDGETS.values(), *_NAMED, "force_model_empty"]
    shown = {name: {what: value for what, value in _shown(getattr(form, name)).items()
                    if what not in ("max_width", "label", "font", "items")}
             for name in named if name not in ("third_body_list", "force_table", "not_modelled_label", "_ephemeris_note_row")}
    return shown | {
        "third bodies": [(body.text(), body.data(Qt.ItemDataRole.UserRole), body.checkState(), body.toolTip()) for body in bodies],
        "lists": {name: [(field.itemText(at), field.itemData(at, Qt.ItemDataRole.ToolTipRole)) for at in range(field.count())]
                  for name in named if isinstance(field := getattr(form, name), QComboBox)},
        "texts": {name: field.text() for name in named if isinstance(field := getattr(form, name), QLineEdit)},
        "shadowing": (form.shadowing_field.current(), form.shadowing_field.combo.toolTip(),
                      form.shadowing_field.combo.isEnabled(), form.shadowing_field.note.text()),
        "gravity": form.to_gravity(), "settings": form.to_sim_settings(), "weather": form.to_space_weather()}


@pytest.mark.parametrize("path", _TEMPLATES, ids=[path.name[:2] for path in _TEMPLATES])
def test_the_environment_looks_as_before(environments, path):
    """Each template's page Environment in Python and in C++."""
    python, native = environments(load_scenario(path))
    assert _apart(_environment(native), _environment(python)) == []


def _edit(field: QWidget, chance: random.Random):
    """One random change that a user can make to ``field``, as a function of the field."""
    if isinstance(field, QListWidget):
        if not field.count():
            return lambda _field: None
        row, state = chance.randrange(field.count()), chance.choice([Qt.CheckState.Checked, Qt.CheckState.Unchecked])
        return lambda field: field.item(row).setCheckState(state)
    if isinstance(field, QComboBox):
        if not field.count():
            return lambda _field: None
        at = chance.randrange(field.count())
        return lambda field: field.setCurrentIndex(at)
    if isinstance(field, QCheckBox):
        on = chance.random() < 0.6
        return lambda field: field.setChecked(on)
    if isinstance(field, (QLineEdit, QPlainTextEdit)):
        text = chance.choice(["", "  ", "/data/SW-All.txt", " table.csv "])
        return lambda field: field.setText(text) if isinstance(field, QLineEdit) else field.setPlainText(text)
    least, most, whole = field.minimum(), field.maximum(), field.property("whole")
    value = chance.choice([one for one in (least, most, 0, 1, 2, 7, 30, 45, *([] if whole else [0.5])) if least <= one <= most])
    return lambda field: field.setValue(value)


def _same_after_edits(python: QWidget, native: QWidget, names: list[str], state, steps: int = 400) -> None:
    """The same random edits of the fields ``names`` of a form in Python and
    in C++: after each, ``state(form)`` is the same for both."""
    chance = random.Random(7)
    for step in range(steps):
        name = chance.choice(names)
        edit = _edit(getattr(native, name), chance)
        for form in (python, native):
            edit(getattr(form, name))
        assert _apart(state(native), state(python)) == [], (step, name)


def test_the_environment_does_what_the_python_one_does(environments, monkeypatch):
    """The same 400 edits of the page in Python and in C++: after each, both
    show the same and give the same gravity, settings and space weather."""
    monkeypatch.setattr(spaceweather, "cached_fetch_path", lambda: Path("/fetched/SW-All.csv"))
    python, native = environments(load_scenario(_TEMPLATES[0]))
    told = []
    native.page.edited.connect(lambda where, _value: told.append(where))
    often = ["third_body_list", "central_body_combo", "atmosphere_model_combo"] * 8
    _same_after_edits(python, native, _shown_fields() + often, _environment)
    record = native.page.record()
    record["gravity"]["third_body_perturbers"] = [
        body for body in native.to_gravity().third_body_perturbers if body in record["gravity"]["third_body_perturbers"]]
    assert native_pages.read(GravityConfig, record["gravity"]) == native.to_gravity()
    assert native_pages.read(SimSettings, record["sim_settings"]) == native.to_sim_settings()
    assert native_pages.read(SpaceWeatherConfig, record["space_weather"] | {"cache_dir": None}) == native.to_space_weather()
    assert set(told) >= {"gravity.central_body", "gravity.third_body_perturbers", "space_weather.source"}


def _shown_fields() -> list[str]:
    """The names of the page Environment's fields that show a part of the scenario."""
    return [*PropagationSetupDialog._FIELD_WIDGETS.values(), "enable_harmonics_check", "polyhedral_gravity_check", "albedo_check"]


@pytest.fixture
def pair(qtbot, qapp, monkeypatch):
    """``pair(make)``: the form that ``make()`` gives, in Python and in C++."""
    apply_theme(qapp, "light")
    library = native_pages.library

    def build(make) -> list[QWidget]:
        forms = []
        for native in (False, True):
            monkeypatch.setattr(native_pages, "library", library if native else lambda: None)
            forms.append(make())
            # A changed model asks before its window closes, and nobody is there to answer.
            qtbot.addWidget(forms[-1], before_close_func=lambda form: getattr(form, "discard", form.close)())
            forms[-1].show()
            assert (forms[-1].findChild(native_pages.NativePage) is not None) == native
        monkeypatch.setattr(native_pages, "library", library)
        return forms

    return build


def _state(form: QWidget, names: list[str], unlike: tuple = ("max_width",)) -> dict:
    """What the fields ``names`` of ``form`` show."""
    shown = {}
    for name in names:
        field = getattr(form, name)
        shown[name] = {what: value for what, value in _shown(field).items() if what not in unlike}
        if isinstance(field, QListWidget):
            bodies = [field.item(row) for row in range(field.count())]
            shown[name] |= {"rows": [(body.text(), body.data(Qt.ItemDataRole.UserRole), body.checkState()) for body in bodies]}
        if isinstance(field, (QLineEdit, QPlainTextEdit)):
            shown[name]["text"] = field.text() if isinstance(field, QLineEdit) else field.toPlainText()
    return shown


def test_a_ground_station_is_as_before(pair):
    """The page of a station looks, takes and gives what the Python one does."""
    names = list(GroundStationEditorDialog._FIELD_WIDGETS.values())
    for config in (None, GroundStationConfig("Kiruna", 67.857128, 20.964325, 402.0, 7.5, 45.25, 135.0)):
        python, native = pair(lambda config=config: GroundStationEditorDialog(config))
        assert native.to_dataclass() == python.to_dataclass() == (config or GroundStationConfig("gs-1", 0.0, 0.0))

        def state(form):
            try:
                return _state(form, names) | {"given": form.to_dataclass()}
            except ScenarioValidationError as problem:
                return _state(form, names) | {"given": str(problem)}

        _same_after_edits(python, native, names, state, 60)


def test_a_link_is_as_before(pair):
    """The page of a link looks, takes and gives what the Python one does,
    with an antenna fixed to the body, a body that no other spacecraft is
    pulled by, and an end that is no longer there."""
    names = list(link_editor.FIELD_WIDGETS)
    links = load_scenario(next(path for path in _TEMPLATES if path.name.startswith("49"))).links
    odd = replace(links[0], transmitter="gone", occulting_bodies=["moon", "venus"], tx_antenna_boresight_b=[1.0, 0.0, 0.5],
                  tx_antenna_beamwidth_deg=12.0, forward_from="gone too")
    for link, bodies in ((links[0], ["moon", "sun"]), (odd, ["moon"]), (links[1], [])):
        python, native = pair(lambda link=link, bodies=bodies: link_editor.LinkEditorDialog(
            link, ["eo-sat", "relay-geo"], ["berlin-gs"], bodies, other_links=["link-1", "link-2"]))
        assert native.to_dataclass() == python.to_dataclass()

        def state(form):
            # The check box says itself what it is about, and each number of a row knows its label.
            shown = _state(form, [*names, "kind_label"], ("max_width",))
            for end in ("tx", "rx"):
                del shown[f"{end}_boresight_check"]["text"]
                for part in ("check", "x", "y", "z"):
                    del shown[f"{end}_boresight_{part}"]["label"]
            given = asdict(form.to_dataclass()) if form.name_edit.text().strip() else {}
            return shown | {"given": {name: float(f"{value:.14g}") if isinstance(value, float) else value
                                      for name, value in given.items()}}  # Python divides by 1e-9, C++ multiplies by 1e9

        _same_after_edits(python, native, names, state, 150)


def test_a_docking_is_as_before(pair):
    """The page of a docking looks, takes and gives what the Python one does,
    joined from the start and during the run, with an approach, with the
    port on an arm, and with a spacecraft and a segment that are no longer
    there."""
    segments = {"eo-sat": ["upper", "fore"], "servicer": ["boom"]}
    numbers = [name for name, path in docking_editor.FIELD_WIDGETS.items() if path.startswith("approach.")]
    names = [name for name in docking_editor.FIELD_WIDGETS if name != "approach_group"]
    joins = DockingConfig("dock", "eo-sat", "gone", port_1_b_m=[0.5, -0.25, 1.125], up_2_b=[0.0, 1.0, 0.0],
                          starts_docked=False, capture_distance_m=0.02, release_at_s=300.0, separation_speed_m_s=0.2)
    flies = DockingConfig("dock", "eo-sat", "servicer", starts_docked=False,
                          approach=ApproachConfig(start_s=300.0, standoff_m=12.5, closing_speed_m_s=0.05))
    grips = [DockingConfig("dock", "eo-sat", "servicer", port_1_segment=name) for name in ("fore", "hand")]
    for docking in (DockingConfig("dock", "eo-sat", "servicer"), joins, flies, *grips):
        python, native = pair(lambda docking=docking: docking_editor.DockingEditorDialog(docking, ["eo-sat", "servicer"],
                                                                                        segments=segments))
        assert native.to_dataclass() == python.to_dataclass() == docking
        assert native.approach_group.isChecked() == python.approach_group.isChecked() == (docking.approach is not None)

        def state(form):
            # Each number of a row knows its label in C++.
            shown = _state(form, names)
            for name in names:
                if name[-2:] in ("_x", "_y", "_z"):
                    del shown[name]["label"]
            return shown | {"given": form.to_dataclass() if form.name_edit.text().strip() else None}

        # Nobody can reach the numbers of an approach that is off.
        _same_after_edits(python, native, [name for name in names if docking.approach or name not in numbers], state, 150)
        for form in (python, native):
            form.approach_group.setChecked(docking.approach is None)
        assert _apart(state(native), state(python)) == []


def test_a_contact_study_is_as_before(pair):
    """The page of a contact study looks, takes and gives what the Python
    one does, at the ports of a docking, over ground, and with a docking
    that is no longer there."""
    names = list(contact_editor.FIELD_WIDGETS)
    ground = ContactStudyConfig("landing", spacecraft="lander", gravity_m_s2=1.62, slope_deg=5.0, tilt_deg=[0.0, 2.0, 1.0],
                                parts_1=["leg 1", "leg 2"], stiffness_n_m=5.0e4)
    for study in (ContactStudyConfig("touch", docking="port"), ground, ContactStudyConfig("lost", docking="gone")):
        python, native = pair(lambda study=study: contact_editor.ContactStudyDialog(study, ["port", "aft"],
                                                                                    ["lander", "client"]))
        assert native.to_dataclass() == python.to_dataclass() == study

        def state(form):
            # Each number of a row, and the line of the parts, know their label in C++ or in Python only.
            shown = _state(form, names)
            for name in names:
                if name[-2:] in ("_0", "_1", "_2") or name.startswith("parts_"):
                    shown[name].pop("label", None)
            return shown | {"given": form.to_dataclass() if form.name_edit.text().strip() else None}

        _same_after_edits(python, native, names, state, 150)


_STEPS = [
    Command("propagate", "Coast", {"stop_condition": "duration", "duration_days": 2.0}),
    Command("propagate", None, {"stop_condition": "epoch", "stop_epoch_utc": "2030-01-05T00:00:00"}),
    Command("propagate", None, {"stop_condition": "event", "event_kind": "pass_end", "spacecraft": "sat-2",
                                "ground_station": "kiruna"}),
    *(Command("propagate", None, {"stop_condition": "event", "event_kind": kind, "spacecraft": "sat-2"} | value)
      for kind, value in (("ascending_node", {}), ("eclipse_end", {}), ("true_anomaly", {"true_anomaly_deg": 90.0}),
                          ("altitude_falling", {"altitude_km": 480.5}), ("distance_rising", {"distance_km": 42164.0}),
                          ("latitude_southbound", {"latitude_deg": -52.5}))),
    Command("maneuver", "Raise", {"spacecraft": "sat-2", "delta_v_m_s": [1.0, -0.25, 3.0], "frame": "vnb"}),
    *(Command("maneuver", None, {
        "spacecraft": "sat-1", "delta_v_m_s": [0.0, 2.0, 0.0], "frame": "rtn", "burn": "finite", "thrust_n": 0.5,
        "isp_s": 230.0, "timing": "centered", "steering": "frame"} | time) for time in ({}, {"burn_time_s": 120.0})),
    Command("lambert_transfer", None, {
        "spacecraft": "sat-1", "target_position_m": [7e6, 0.0, 1.5], "time_of_flight_s": 5400.0, "num_revolutions": 2,
        "max_distance_target_m": 10.0, "min_orbit_radius_m": 6.4e6}),
    Command("assignment", None, {"target": "sat-2.phasing_keeping.isp_s", "value": 220.0}),
    Command("assignment", None, {"target": "sat-1.power.mode", "value": "imaging"}),
    Command("assignment", None, {"target": "sat-1.power.mode", "value": "a mode that is gone"}),
    Command("report", None, {"series": ["sat-1.position_N", "gone.position_N"]}),
    Command("if", None, {"condition": "t_s > 3600"}),
    Command("while", "Again", {"condition": "t_s < 3600"}),
    Command("script_block", None, {"code": "a = 1\nb = 2\n"}),
]


@pytest.mark.parametrize("command", [*(Command(kind) for kind in SUPPORTED_COMMAND_KINDS), *_STEPS],
                         ids=lambda command: f"{command.kind}{'' if command.params else ' new'}")
def test_a_mission_step_is_as_before(pair, command):
    """The form of each kind of mission step looks, takes and gives what the
    Python one does."""
    python, native = pair(lambda: mission_sequence_editor._CommandEditorDialog(
        command, spacecraft_names=["sat-1", "sat-2"], series_names=["sat-1.position_N", "sat-1.velocity_N"],
        ground_station_names=["berlin", "kiruna"], power_modes_of={"sat-1": ["safe", "imaging"], "sat-2": ["safe"]}))
    names = {"report": ["report_series_list", "report_filter_edit"], "script_block": ["script_code_edit"]}.get(
        command.kind) or list(mission_sequence_editor._PAGE_FIELDS[command.kind])

    def state(form):
        shown = _state(form, ["label_edit", *names], ("max_width", "items"))
        for name in names:
            if isinstance(getattr(form, name), QComboBox):
                shown[name]["offers"] = [text for text, _value in _shown(getattr(form, name))["items"]]
            if not getattr(form, name).isVisible():  # the first time a row shows, it is laid out
                shown[name] = {"visible": False}
        shown |= {name: getattr(form, name).text() for name in ("report_summary_label",) if command.kind == "report"}
        return shown | {"given": form._collect_params(command.kind), "paths": [
            field_paths.path_of(getattr(form, name)) for name in names if name != "report_filter_edit"]}

    if command.params:
        assert native.to_dataclass() == python.to_dataclass() == command
    assert _apart(state(native), state(python)) == []
    _same_after_edits(python, native, ["label_edit", *names], state, 80)


def test_a_mission_step_keeps_a_spacecraft_that_is_gone(pair):
    """A step of a spacecraft that the scenario has no more does not get
    another one when its form opens."""
    for command in (Command("maneuver", None, {"spacecraft": "gone", "delta_v_m_s": [1.0, 0.0, 0.0], "frame": "rtn"}),
                    Command("propagate", None, {"stop_condition": "event", "event_kind": "periapsis", "spacecraft": "gone"}),
                    Command("assignment", None, {"target": "gone.station_keeping.thrust_n", "value": 1.0})):
        for form in pair(lambda command=command: mission_sequence_editor._CommandEditorDialog(command, spacecraft_names=["sat-1"])):
            assert form.to_dataclass() == command


def _config_state(names: list[str], unlabelled: tuple = ()):
    """What the fields ``names`` of a form show and what the form gives.
    ``unlabelled``: a field whose label only C++ connects with it, or that is one."""
    def state(form) -> dict:
        shown = _state(form, names, ("max_width", "items"))
        for name in names:
            field = getattr(form, name)
            if isinstance(field, QComboBox):
                shown[name]["offers"] = [field.itemText(at) for at in range(field.count())]
                shown[name]["now"] = field.currentText()
                if field.isEditable():
                    del shown[name]["current"]
            if name in unlabelled:
                del shown[name]["label"]
            if not field.isVisible():  # the first time a row shows, it is laid out
                shown[name] = {"visible": False}
        try:
            given = asdict(form.to_dataclass())
        except (ValueError, ScenarioValidationError) as problem:
            given = {"problem": str(problem)}
        return shown | {"given": given}

    return state


_DISPERSIONS = [None, *(
    DispersionConfig("sat-1", quantity, kind, bounds=[0.25, 0.75] if kind != "normal" else None, mean=0.5, std_deviation=0.125,
                     element_spread={"eccentricity": 1e-3}, angle_std_deg=2.0, target="sat-1_mrpFeedback.K")
    for quantity in DISPERSION_QUANTITIES for kind in DISPERSION_KINDS_BY_QUANTITY[quantity])]


@pytest.mark.parametrize("item", _DISPERSIONS, ids=lambda item: f"{item.quantity} {item.kind}" if item else "new")
def test_a_dispersion_is_as_before(pair, item):
    """The form of each quantity looks, takes and gives what the Python one
    does; a bound that nobody edited is saved as it was read."""
    own = {"sat-1": {"dry_mass_kg": 50.0, "propellant_mass_kg": 12.5}, "sat-2": {}}
    python, native = pair(lambda: monte_carlo_editor._DispersionEditorDialog(["sat-1", "sat-2"], item, nominals=own))
    names = [name for name in monte_carlo_editor._DISPERSION_FIELDS if name != "writes_label"]
    for form in (python, native):
        for key, spin in form.element_spins.items():
            setattr(form, key, spin)
    state = _config_state([*names, *ORBIT_ELEMENT_SPREAD_KEYS], ("bounds_lo_spin", "bounds_hi_spin"))
    assert _apart(state(native), state(python)) == []
    for form in (python, native):
        form.show_writes(([("get_spacecraft().hub.mHub", "the hub")], ""))
    assert _apart(_state(native, ["writes_label"]), _state(python, ["writes_label"])) == []
    edited = [name for name in names if name != "units_label"]
    _same_after_edits(python, native, [*edited, "quantity_combo", "quantity_combo", "eccentricity"], state, 80)


def test_a_requirement_is_as_before(pair):
    """The form of a requirement looks, takes and gives what the Python one does."""
    names = ["name_edit", "spacecraft_combo", "outcome_combo", "limit_kind_combo", "limit_spin", "confidence_spin",
             "allowed_check", "allowed_spin"]
    for item in (MonteCarloRequirementConfig("R-1", "sat-1", "lowest_altitude"),
                 MonteCarloRequirementConfig("R-2", "gone", "my_own", at_most=3.5, confidence=0.9, max_probability=0.01),
                 MonteCarloRequirementConfig("R-3", "sat-2", "no longer there", at_least=-2.0)):
        python, native = pair(lambda item=item: monte_carlo_editor._RequirementEditorDialog(
            ["sat-1", "sat-2"], item, custom_outcomes=("my_own",)))
        assert native.to_dataclass() == python.to_dataclass() == item

        state = _config_state(names, ("allowed_check", "limit_kind_combo", "limit_spin"))
        assert _apart(state(native), state(python)) == []
        _same_after_edits(python, native, names, state, 80)


def test_an_outcome_is_as_before(pair):
    """The form of an outcome looks, takes and gives what the Python one
    does, with a series that no run records and without a list of them."""
    names = ["name_edit", "spacecraft_combo", "series_combo", "series_note", "reduction_combo", "column_edit"]
    series = ["sat-1.altitude", "sat-1.position_N", "sat-2.altitude"]
    for item, offered in ((MonteCarloOutcomeConfig("a", "sat-1", "position_N", "maximum_magnitude"), series),
                          (MonteCarloOutcomeConfig("b", "sat-2", "position_N", "final", "x"), series),
                          (MonteCarloOutcomeConfig("c", "gone", "altitude", "mean"), series),
                          (MonteCarloOutcomeConfig("d", "sat-2", "", "mean"), [])):
        python, native = pair(lambda item=item, offered=offered: monte_carlo_editor._OutcomeEditorDialog(
            ["sat-1", "sat-2"], item, series_names=offered))
        state = _config_state(names)
        assert native.to_dataclass() == python.to_dataclass() == item
        python.series_combo.setToolTip("")  # C++ has it on what the field is in
        assert _apart(state(native), state(python)) == []
        for step, text in enumerate(("typed", "altitude", "", "position_N")):
            for form in (python, native):
                form.series_combo.setCurrentText(text)
                form.spacecraft_combo.setCurrentIndex(step % 2)
            assert _apart(state(native), state(python)) == [], text
        _same_after_edits(python, native, [name for name in names if name not in ("series_note", "series_combo")], state, 40)


_TARGETS = {"spacecraft": ["sat-1", "sat-2"], "ground_station": ["berlin", "kiruna"],
            "command": [("Coast", "propagate"), ("GOI", "maneuver"), ("Trim", "maneuver")]}


@pytest.mark.parametrize("item", [
    SweepVariableConfig("orbit.altitude_km", "sat-2", values=[400.0, 500.0]),
    SweepVariableConfig("orbit.altitude_km", "gone", start=400.0, stop=600.5, count=3),
    SweepVariableConfig(next(value for value, spec in SWEEPABLE_VALUES.items() if spec.scope == "run"), None, values=[1.5]),
    SolveVariableConfig("orbit.altitude_km", "sat-2", perturbation=0.5, maximum=700.0),
    SolveVariableConfig("orbit.altitude_km", "gone"),
    SolveGoalConfig("GOI", "sat-2", "eccentricity", 0.0, 0.001),
    SolveGoalConfig("gone", "gone too", "radius_km", 7000.0, 0.5),
], ids=lambda item: f"{type(item).__name__} {getattr(item, 'target', '')}")
def test_what_a_study_changes_is_as_before(pair, item):
    """The forms of a sweep's and a solve's variables and goals look, take
    and give what the Python ones do."""
    kind, names = {
        SweepVariableConfig: (sweep_editor._VariableForm, [
            "value_combo", "target_combo", "mode_combo", "values_edit", "start_spin", "stop_spin", "count_spin"]),
        SolveVariableConfig: (solve_editor._VariableForm, ["value_combo", "target_combo", *(
            f"{name}_{part}" for name, *_rest in solve_editor._OPTIONAL for part in ("check", "spin"))]),
        SolveGoalConfig: (solve_editor._GoalForm, [
            "command_combo", "spacecraft_combo", "quantity_combo", "target_spin", "tolerance_spin"]),
    }[type(item)]

    def make() -> QDialog:
        form = kind(_TARGETS, item)
        finish_form(form)  # as the page that shows it does
        return form

    python, native = pair(make)
    assert native.to_dataclass() == python.to_dataclass() == item

    def state(form):
        numbers = [name for name in names if name.endswith(("_check", "_spin"))]
        shown = _config_state(names, tuple(numbers) if isinstance(item, SolveVariableConfig) else ())(form)
        if isinstance(item, SolveVariableConfig):  # these numbers had the font of text in Python
            shown |= {name: {what: value for what, value in shown[name].items() if what not in ("font", "height")}
                      for name in numbers}
        return shown | ({"owner": form.target_label.text()} if hasattr(form, "target_label") else {})

    assert _apart(state(native), state(python)) == []
    _same_after_edits(python, native, names, state, 150)


_PARTS = [
    ModelPartConfig("box", "box", dimensions_m={"x": 0.5, "y": 0.25, "z": 1.0}, mass_kg=4.0, excluded_faces=["-z"], group="wing",
                    material="aluminium_6061_t6", maturity="layout", subsystem="structure"),
    ModelPartConfig("a prism", "prism", {"width_across_flats": 1.0, "height": 2.0}, sides=6, maturity="gone"),
    ModelPartConfig("a cylinder", "cylinder", {"diameter": 0.3, "height": 0.5}, segments=64, visible=False),
    ModelPartConfig("a cone", "cone", {"base_diameter": 0.6, "height": 0.25}, material="gone", counts_toward_mass=False),
    ModelPartConfig("a sphere", "sphere", {"diameter": 0.3}, in_surface_model=False),
    ModelPartConfig("a panel", "panel", {"width": 1.0, "length": 2.0, "thickness": 0.03}, distribution="shell"),
    ModelPartConfig("a mesh", "mesh", mesh_index=0, mesh_group="bus", scale=[1.0, 2.0, 0.5]),
]


def _part_form(form: ModelEditorDialog) -> dict:
    """What the part form shows and what it gave the model."""
    shown = {}
    for key, widget in form.part_widgets.items():
        for at, field in enumerate(widget if isinstance(widget, list) else [widget]):
            if key == "face_properties":
                seen = {"rows": [[field.item(row, column).text() for column in (0, 2, 3, 4)] for row in range(field.rowCount())],
                        "tips": [field.item(row, 4).toolTip() for row in range(field.rowCount())],
                        "materials": [field.cellWidget(row, 1).currentData() for row in range(field.rowCount())]}
            elif key == "place":
                seen = {name: _shown(getattr(field, name)) for name in ("turn_axis", "turn_minus", "turn_plus", "place_button",
                                                                        "point_button", "mirror_button")}
            else:
                seen = _shown(field)
                del seen["max_width"]
            if isinstance(widget, list) or key.startswith("face:") or key in ("mass_from_density", "visible", "color"):
                seen.pop("label")  # only C++ or only Python connects one with it
            shown[key, at] = seen
    return shown | {"model": asdict(form.model()), "list": [form.parts_list.item(row).text() for row in range(form.parts_list.count())]}


def test_the_part_form_is_as_before(pair):
    """The model editor's form of a part of every shape shows, takes and
    gives what the Python one does."""
    def make() -> ModelEditorDialog:
        model = SpacecraftModelConfig(
            parts=copy.deepcopy(_PARTS), meshes=[ModelMeshConfig("a.obj", "mm", "y")],
            groups=[ModelGroupConfig("wing", position_b_m=[0.0, 1.0, 0.0])],
            face_properties=[FacePropertyConfig("box", "+x", "aluminium_6061_t6", 0.123456789, None)])
        return ModelEditorDialog(model, spacecraft_name="sat-1", base_dir=lambda: None)

    python, native = pair(make)
    for row, part in enumerate(_PARTS):
        for form in (python, native):
            form.parts_list.setCurrentRow(row)
        assert _apart(_part_form(native), _part_form(python)) == [], part.name
        fields = [(key, at) for key, widget in native.part_widgets.items() for at in range(len(widget) if isinstance(widget, list) else 1)
                  if key not in ("name", "subsystem", "place", "group", "color", "mass_from_density", "face_properties")]
        chance = random.Random(row)
        for step in range(30):
            key, at = chance.choice(fields)

            def of(form, key=key, at=at):
                widget = form.part_widgets[key]
                return widget[at] if isinstance(widget, list) else widget

            edit = _edit(of(native), chance)
            for form in (python, native):
                edit(of(form))
            assert _apart(_part_form(native), _part_form(python)) == [], (part.name, step, key)


def test_the_faces_of_a_part_are_as_before(pair):
    """The table of faces gives each face what is typed for it, and leaves a
    number that was not touched as it was."""
    def make() -> ModelEditorDialog:
        model = SpacecraftModelConfig(parts=[copy.deepcopy(_PARTS[0])], face_properties=[
            FacePropertyConfig("box", "+x", "", 0.123456789, None), FacePropertyConfig("box", "-y", "", None, 0.5)])
        return ModelEditorDialog(model, spacecraft_name="sat-1", base_dir=lambda: None)

    forms = pair(make)
    for row, column, text in ((3, 2, "0.25"), (4, 3, "2"), (4, 3, "0,75"), (3, 3, ""), (3, 2, ""), (0, 3, "0.1")):
        for form in forms:
            form.part_widgets["face_properties"].item(row, column).setText(text)
        python, native = ([asdict(face) for face in form.model().face_properties] for form in forms)
        assert native == python, (row, column, text)
        assert [("[0, 1]" in form.faces_problem()) for form in forms] == [text == "2"] * 2
    assert native[0]["diffuse_coeff"] == 0.123457  # its own row was edited: what the cell says counts


def test_the_words_of_a_table_cover_the_schemas_values(qtbot):
    """The Drive and Model lists of the tables have every value that the schema knows."""
    from spacemissionstudio.schema.scenario import SLOSH_MODELS, SOLAR_ARRAY_DRIVES

    page = native_pages.NativePage("spacecraft.power")
    qtbot.addWidget(page)
    for path, column, known in (("solar_arrays", 12, SOLAR_ARRAY_DRIVES), ("slosh", 1, SLOSH_MODELS)):
        widget = page.list(path)
        widget.add_button.click()
        words = []
        for value in known:
            widget.table.item(0, column).setText(value)
            assert next(iter(widget.to_list()))["drive" if path == "solar_arrays" else "model"] == value
            words.append(value)
        editor = widget.table.itemDelegateForColumn(column).createEditor(widget.table, QStyleOptionViewItem(), widget.table.model().index(0, column))
        assert [editor.itemData(at) for at in range(editor.count())] == words


def test_units_are_read_as_in_python():
    """A typed unit gives the same value, bit for bit, and the same message in C++ as ``gui.units.convert_typed``."""
    import json

    choose = random.Random(1)
    names = [*units._ATOMS, *units._TEMPERATURES]
    shown = [units.display(unit) for unit in units._DISPLAY] + ["px", "h LTAN", "", "-", "dB"]
    typed = [*names, *(name.upper() for name in names if name.isascii()), *(name[:-1] for name in names if len(name) > 1), *units._DISPLAY,
             "qq", "m^", "m/", "/m", "m//s", "m^-", "kg m^2/s^2", "1/s", "m2", "m-2", "(m", "^2", "2", "deg C", "° C"]
    numbers = ["12", "0.1", "1e-3", "-7", "1,5", ".5", "3.", "6378.1363", "1.18e-9", "123456.789"]
    wrong = []
    for unit in typed:
        for field in shown:
            number = choose.choice(numbers)
            try:
                expected = {"value": units.convert_typed(number, unit, field)}
            except units.UnitProblem as problem:
                expected = {"problem": str(problem), "stillTyping": problem.still_typing}
                if "another quantity" in str(problem):
                    continue  # C++ names the quantity's units instead
            given = json.loads(native_pages.library().sms_pages_convert(number.encode(), unit.encode(), field.encode()))
            if given != expected:
                wrong.append((number, unit, field, expected, given))
    assert wrong[:5] == []
