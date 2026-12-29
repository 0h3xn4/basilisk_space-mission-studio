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
"""Scenario › Payloads (gui.payload_editor and gui.payload_result, schema
45, decisions PAY-1 to PAY-6): every field is a form row, a payload follows
a renamed spacecraft, and its numbers follow the edits and the last run."""

from dataclasses import fields

import numpy as np
import pytest

from spacemissionstudio import api
from spacemissionstudio.schema import load_scenario, payloads

pytestmark = pytest.mark.requires_gui


@pytest.fixture
def editor(qtbot):
    from spacemissionstudio.gui.scenario_editor import ScenarioEditorWidget

    widget = ScenarioEditorWidget()
    qtbot.addWidget(widget)
    widget.from_scenario(load_scenario(api.template("26_earth_observation_data_downlink.json")))
    return widget


def _computed(editor, qtbot, scenario=None):
    """The result section with the numbers of the scenario as it is."""
    section = editor.payloads_group.result
    section.set_scenario(scenario or editor.to_scenario())
    section.wait()
    qtbot.waitUntil(lambda: not section.worker.busy, timeout=20000)  # [ms]
    return section


def test_every_field_of_a_payload_has_a_row_or_a_column():
    """No field of the section is without a widget."""
    from spacemissionstudio.gui import payload_specs as specs

    shared = {field.name for field in fields(payloads.PayloadConfig)} - {"kind", *payloads.PAYLOAD_KINDS}
    assert {spec.key for spec in specs.CARRIER if spec.kind != "title"} == shared
    assert set(specs.FORMS) == set(specs.NOUNS) == {kind for kind, _label in specs.KIND_LABELS} == set(payloads.PAYLOAD_KINDS)
    for kind, form in specs.FORMS.items():
        assert {spec.key for spec in form if spec.kind != "title"} == {
            f"{kind}.{field.name}" for field in fields(payloads.KIND_RECORDS[kind])} - {
            f"{kind}.{table.field}" for table in specs.LISTS.get(kind, ())}, kind
        for table in specs.LISTS.get(kind, ()):
            assert [column.field for column in table.columns] == [field.name for field in fields(table.record)]
            assert len(table.new) == len(table.columns) - 1
    assert {mode for mode, _label in specs.SCAN_LABELS} == set(payloads.SCAN_MODES)
    assert {mode for mode, _label in specs.RADAR_LABELS} == set(payloads.RADAR_MODES)
    assert {name for name, _label in specs.DETECTOR_LABELS} == set(payloads.INFRARED_DETECTORS)
    assert {name for name, _label in specs.ANTENNA_LABELS} == set(payloads.OCCULTATION_ANTENNAS)
    assert {name for name, _label in specs.SENSOR_LABELS} == set(payloads.ALTIMETER_SENSORS)
    assert {name for name, _label in specs.TRACKING_LABELS} == set(payloads.SURVEILLANCE_TRACKING)
    assert tuple(number for number, _label in specs.COLOUR_LABELS) == payloads.BROADBAND_COLOURS


def test_a_camera_is_added_edited_and_removed(editor):
    """Add, an edit and Remove reach the scenario, and the numbers show only with a payload."""
    page = editor.payloads_group.list
    assert editor.to_scenario().payloads is None and editor.payloads_group.result.isHidden()
    page.add("optical")
    item = editor.to_scenario().payloads.items[0]
    assert (item.name, item.kind, item.spacecraft) == ("camera-1", "optical", [])
    assert not editor.payloads_group.result.isHidden()

    carrier, camera = page.inline.form.forms
    carrier.inputs["duty_cycle"].boxes[0].setValue(0.25)
    camera.inputs["optical.focal_length_mm"].boxes[0].setValue(900.0)
    page.inline.form.lists[0].table.item(0, 1).setText("443")
    page.flush()
    item = editor.to_scenario().payloads.items[0]
    assert (item.duty_cycle, item.optical.focal_length_mm, item.optical.bands[0].center_nm) == (0.25, 900.0, 443.0)
    assert item.optical.bands[0].pixel_pitch_um is None

    page.remove_button.click()
    assert editor.to_scenario().payloads is None and editor.payloads_group.result.isHidden()


def test_a_radar_is_added_from_the_menu_and_its_rows_follow_the_mode(editor, qtbot):
    """Each kind is in Add's menu and opens its own form, which has numbers from the start (decision PAY-10)."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.gui.payload_specs import add_entries

    page, kinds = editor.payloads_group.list, [entry[0] for entry in add_entries()]
    assert [action.text() for action in page.add_menu.actions()] == [entry[1] for entry in add_entries()]
    assert set(kinds) == set(payloads.PAYLOAD_KINDS)
    page.add("optical")
    page.add_menu.actions()[kinds.index("radar")].trigger()
    item = editor.to_scenario().payloads.items[1]
    assert (item.name, item.kind, item.optical, item.radar) == ("radar-1", "radar", None, payloads.RadarConfig())
    section = _computed(editor, qtbot)
    assert section.case.value("Noise-equivalent backscatter") < -15.0 and section.table.isHidden()

    form = page.inline.form
    assert not form.lists and form.forms[1].inputs["radar.scene_length_km"].widget.isHidden()
    mode = form.forms[1].inputs["radar.mode"].widget
    mode.setCurrentIndex(mode.findData("spotlight"))
    assert not form.forms[1].inputs["radar.scene_length_km"].widget.isHidden()
    page.flush()
    assert editor.to_scenario().payloads.items[1].radar.mode == "spotlight"
    assert _computed(editor, qtbot).case.value("Time of a scene") > 1.0

    page.list_widget.setCurrentRow(0)
    assert page.inline.form.lists


@pytest.mark.parametrize("entry", ["Camera (sunlight)", "Thermal infrared camera", "Imaging radar (SAR)",
                                   "Receiver for ships (AIS)", "Receiver for aircraft (ADS-B)",
                                   "Receiver for devices on the ground (IoT)",
                                   "Weather profiles from GNSS (radio occultation)", "Radar altimeter", "Laser altimeter",
                                   "Camera for other satellites and debris",
                                   "Broadband antenna with several beams"])
def test_a_new_payload_of_each_entry_has_numbers_and_no_note(editor, qtbot, entry):
    """What Add makes is a design that works: numbers in each row, nothing to correct, and a change is applied."""
    pytest.importorskip("Basilisk")
    from spacemissionstudio.gui.payload_specs import add_entries

    assert len(add_entries()) == 11  # the number of the cases above
    kind = next(kind for kind, label, *_rest in add_entries() if label == entry)
    next(action for action in editor.payloads_group.list.add_menu.actions() if action.text() == entry).trigger()
    editor.to_scenario().validate()
    section = _computed(editor, qtbot)
    assert section.case is not None and section.case.kind == kind
    assert all(np.isfinite(value.value) for value in section.case.values)
    assert not section.case.notes
    page = editor.payloads_group.list
    page.inline.form.forms[0].inputs["power_w"].boxes[0].setValue(321.0)
    page.flush()
    assert editor.to_scenario().payloads.items[0].power_w == 321.0


def test_a_receiver_shows_its_regions_after_a_run(editor, qtbot):
    """A region is a row of the form's table, and of the numbers along the run (decision PAY-17)."""
    pytest.importorskip("Basilisk")
    page = editor.payloads_group.list
    page.add("receiver")
    page.inline.form.lists[0].add_button.click()
    page.flush()
    scenario = editor.to_scenario()
    assert [region.transmitters for region in scenario.payloads.items[0].receiver.regions] == [500.0]
    scenario.sim_settings.duration_days = 0.01
    section = editor.payloads_group.result
    section.set_run(scenario, api.run(scenario))
    section = _computed(editor, qtbot, scenario)
    assert section.run_table.row_count() == 1 and section.run_table.header_text(0) == "Region"
    labels = [section.channel_combo.itemText(index) for index in range(section.channel_combo.count())]
    assert "Transmitters in reach" in labels and "Swath [km]" not in labels
    section.channel_combo.setCurrentIndex(labels.index("Transmitters in reach"))
    assert np.max(section.chart.course()[1]) > 100.0


def test_the_profiles_of_a_run_are_on_a_map(editor, qtbot, tmp_path):
    """One dot for each profile, a colour for each navigation system, and one row of the file for each (PAY-20)."""
    pytest.importorskip("Basilisk")
    editor.payloads_group.list.add("occultation")
    scenario = editor.to_scenario()
    scenario.sim_settings.duration_days = 0.02
    section = editor.payloads_group.result
    section.set_run(scenario, api.run(scenario))
    section = _computed(editor, qtbot, scenario)
    places = section.map.places
    assert not section.map.isHidden() and places.groups == ["GPS", "Galileo"] and len(places.group) > 5
    assert not section.map.grab().isNull()
    assert len(section.save(tmp_path / "p.csv").read_text(encoding="utf-8").splitlines()) == len(places.group) + 1
    editor.payloads_group.list.add("receiver")
    scenario.payloads = editor.to_scenario().payloads
    assert _computed(editor, qtbot, scenario).map.isHidden()


def test_the_ground_track_of_an_altimeter_is_on_the_map(editor, qtbot):
    """A line, and a dot for each crossing of the equator. The rows of the form follow the kind of pulses (PAY-21)."""
    pytest.importorskip("Basilisk")
    editor.payloads_group.list.add("altimeter")
    rows = editor.payloads_group.list.inline.form.forms[1].inputs
    assert not rows["altimeter.wave_height_m"].widget.isHidden() and rows["altimeter.telescope_m"].widget.isHidden()
    scenario = editor.to_scenario()
    scenario.sim_settings.duration_days = 0.07
    section = editor.payloads_group.result
    section.set_run(scenario, api.run(scenario))
    drawing = _computed(editor, qtbot, scenario).map
    assert not drawing.isHidden() and len(drawing.track_deg) > 100 and drawing.places.groups == ["Northward", "Southward"]
    assert not drawing.grab().isNull()


def test_the_beams_of_a_broadband_antenna_are_drawn(editor, qtbot):
    """Each beam's outline, in the colour of its part of the band; other kinds have no drawing (decision PAY-29)."""
    from PySide6.QtGui import QColor, QImage

    pytest.importorskip("Basilisk")
    from spacemissionstudio.gui.beam_pattern import BeamPattern
    from spacemissionstudio.gui.payload_specs import add_entries

    page = editor.payloads_group.list
    for wanted in ("altimeter", "broadband"):
        entry = next(label for kind, label, *_rest in add_entries() if kind == wanted)
        next(action for action in page.add_menu.actions() if action.text() == entry).trigger()
        page.flush()
        section = _computed(editor, qtbot)
        assert section.case.kind == wanted and section.pattern.isHidden() == (wanted == "altimeter")
    drawing = BeamPattern()
    qtbot.addWidget(drawing)
    drawing.set_pattern(section.case.pattern)
    drawing.resize(500, 400)
    assert len(drawing.pattern.outlines_km) == 19 and set(drawing.pattern.group) == {0, 1, 2, 3}
    scale, below, _edges = drawing.view()
    zoom = 4  # so that the thin line covers whole pixels wherever the font puts the drawing
    picture = QImage(drawing.size() * zoom, QImage.Format.Format_ARGB32)
    picture.setDevicePixelRatio(zoom)
    drawing.render(picture)
    for outline, group in zip(drawing.pattern.outlines_km[:4], drawing.pattern.group):
        x, y = (int(zoom * value) for value in (below.x() + scale * outline[0][0], below.y() - scale * outline[0][1]))
        wanted = QColor(drawing.style["outlines"][group])
        near = [picture.pixelColor(x + dx, y + dy) for dx in range(-4, 5) for dy in range(-4, 5)]
        assert min(abs(c.red() - wanted.red()) + abs(c.green() - wanted.green()) + abs(c.blue() - wanted.blue())
                   for c in near) < 6


def test_a_wrong_cell_of_a_band_is_not_applied_and_is_named(editor):
    """A band that does not parse keeps the last good values, and the message names its row."""
    page = editor.payloads_group.list
    page.add("optical")
    page.inline.form.lists[0].table.item(1, 2).setText("wide")
    page.flush()
    assert "Band row 2: Width [nm] 'wide' is not a number" in page.inline.banner.label.text()
    assert editor.to_scenario().payloads.items[0].optical.bands[1].width_nm == 35.0


def test_a_payload_follows_its_renamed_spacecraft(editor):
    """A new name of the spacecraft goes into the payload that it carries."""
    page, name = editor.payloads_group.list, editor.to_scenario().spacecraft[0].name
    page.from_section(payloads.PayloadsConfig(items=[
        payloads.PayloadConfig("camera", spacecraft=[name], optical=payloads.OpticalConfig())]))
    editor.show_spacecraft(0)
    editor._spacecraft_nodes[0].form.name_edit.setText("eye")
    editor.flush_forms()
    assert editor.to_scenario().payloads.items[0].spacecraft == ["eye"]
    assert "on eye" in page.list_widget.item(0).text()


def test_the_numbers_follow_the_design_and_say_what_is_wrong(editor, qtbot):
    """The numbers change with an edit, and a payload past the horizon shows the reason in their place."""
    pytest.importorskip("Basilisk")
    page = editor.payloads_group.list
    page.add("optical")
    section = _computed(editor, qtbot)
    swath = section.case.value("Swath")
    assert dict((label, value) for label, value, _unit in section.sheet.rows)["Swath"] == f"{swath:.4g}"
    assert section.table.row_count() == 4 and section.table.header_text(1) == "Pixel along [m]"
    assert section.run_body.isHidden() and "Run the scenario" in section.run_label.text()
    assert "design.design_case(scenario, name='camera-1')" in section.script_text().replace(chr(34), "'")

    page.inline.form.forms[1].inputs["optical.pixels_across"].boxes[0].setValue(4000)
    page.flush()
    assert _computed(editor, qtbot).case.value("Swath") == pytest.approx(swath / 2.0, rel=0.01)

    page.inline.form.forms[0].inputs["off_nadir_deg"].boxes[0].setValue(85.0)
    page.flush()
    section = _computed(editor, qtbot)
    assert "past the horizon" in section.status_label.text() and section.body.isHidden()


def test_a_payload_along_a_run_is_drawn_saved_and_not_shown_for_another_orbit(editor, qtbot, tmp_path):
    """The drawing, the CSV file and the script of a run; another orbit asks for a new run (decision PAY-5)."""
    pytest.importorskip("Basilisk")
    editor.payloads_group.list.add("optical")
    scenario = editor.to_scenario()
    scenario.sim_settings.duration_days = 0.01
    result = api.run(scenario)
    section = editor.payloads_group.result
    section.set_run(scenario, result)
    section = _computed(editor, qtbot, scenario)
    assert section.along is not None, section.run_label.text()
    t_s, angle_deg = section.chart.course()
    assert len(t_s) == len(section.along.time_s) and np.nanmin(angle_deg) >= 0.0
    assert not section.chart.grab().isNull()
    assert section.save(tmp_path / "camera.csv").read_text(encoding="utf-8").startswith("time [s],Angle off nadir [deg]")
    assert "over_run.payload_over_run(result, scenario" in section.script_text().replace(chr(34), "'")

    scenario.payloads.items[0].optical.focal_length_mm = 900.0  # the payload is no part of the run
    assert _computed(editor, qtbot, scenario).along is not None
    scenario.spacecraft[0].dry_mass_kg += 1.0
    section = _computed(editor, qtbot, scenario)
    assert section.along is None and "Run it again" in section.run_label.text()


def test_the_drawing_has_a_gap_where_a_value_is_missing(qtbot):
    """No line joins the times on both sides of a missing value."""
    from spacemissionstudio.gui.course_chart import CourseChart

    chart = CourseChart()
    qtbot.addWidget(chart)
    chart.set_course("Swath [km]", np.arange(8.0), [1.0, 2.0, 3.0, np.nan, np.nan, 5.0, 6.0, 7.0])
    assert [len(t_s) for t_s, _values in chart._pieces(100)] == [3, 3]
    assert not chart.grab().isNull()


def test_a_payload_is_passed_on_to_its_spacecraft_as_one_edit(editor, qtbot):
    """Ticked parts reach the scenario with the button, the row then says that it has the same, and an old value is
    marked after the next edit (decisions PAY-7 to PAY-9)."""
    pytest.importorskip("Basilisk")
    page, section = editor.payloads_group.list, editor.payloads_group.pass_on
    page.empty_state.button.menu().actions()[0].trigger()
    page.inline.form.forms[0].inputs["power_w"].boxes[0].setValue(20.0)
    page.flush()
    _computed(editor, qtbot)
    assert not section.isHidden() and not section.button.isEnabled()
    assert not section.rows["detector"][0].isEnabled() and "operations plan" in section.rows["detector"][2].text()
    changes = []
    editor.changed.connect(lambda: changes.append(1))
    for part in ("instrument", "heat"):
        section.rows[part][0].setChecked(True)
    section.node_combo.setCurrentText("camera")
    section.button.click()
    spacecraft = editor.to_scenario().spacecraft[0]
    assert changes and spacecraft.data_handling.instruments[-1].name == "camera-1"
    assert spacecraft.thermal.dissipations[-1].node == "camera"
    _computed(editor, qtbot)
    assert section.rows["instrument"][2].text().startswith("The scenario has the same")
    page.inline.form.forms[0].inputs["duty_cycle"].boxes[0].setValue(0.5)
    page.flush()
    _computed(editor, qtbot)
    old = section.rows["instrument"][2].text()
    assert old.startswith("The scenario has ") and "same" not in old
