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
"""The example for NASA cFS is made again from an empty scenario, with the
forms of the app only (the owner, 2026-12-30: each feature and setting of an
example must be recreatable by the user from scratch in a new scenario).

The test clicks and types in the window as a user does: File › New scenario,
then page by page. No JSON is typed. The body, with a 3D model of 154
parts, its mass, its inertia and its facets, is taken from the satellite
gallery.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import Qt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from field_probe import diff  # noqa: E402 -- the folder is on the path only now

from spacemissionstudio import api  # noqa: E402
from spacemissionstudio.engine.satellite_gallery import BY_KEY  # noqa: E402

pytestmark = pytest.mark.requires_gui

def _type(box, value) -> None:
    """The number typed into a spin box, whole: what its decimals would cut shows as a difference."""
    box.lineEdit().setText(f"{value!r}")
    box.interpretText()
    box.editingFinished.emit()


def _pick(combo, value) -> None:
    index = max(combo.findData(value), combo.findText(value))
    assert index >= 0, f"{value} is not offered: {[combo.itemText(k) for k in range(combo.count())]}"
    combo.setCurrentIndex(index)


def _cells(table, row: int, **texts) -> None:
    for name, text in texts.items():
        table.set_cell(row, table.column(name), str(text))


@pytest.fixture
def window(qtbot, monkeypatch):
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    found = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(found)
    found.commands.action("file.new").trigger()
    return found


def _show(editor, item) -> None:
    editor.page_tree.tree.setCurrentItem(item)


def _general_and_environment(editor, want) -> None:
    editor.name_edit.setText(want.name)
    _pick(editor.simulation_mode_combo, want.simulation_mode)
    editor.epoch_edit.setText(want.epoch_utc)
    editor.description_edit.setPlainText(want.description)
    _show(editor, editor.environment_item)
    form, settings = editor._environment_form, want.sim_settings
    form.enable_harmonics_check.setChecked(True)
    form.central_body_degree_spin.setValue(want.gravity.central_body_degree)
    for row in range(form.third_body_list.count()):
        item = form.third_body_list.item(row)
        named = item.data(Qt.ItemDataRole.UserRole) or item.text().lower()
        item.setCheckState(Qt.CheckState.Checked if named in want.gravity.third_body_perturbers else Qt.CheckState.Unchecked)
    _type(form.duration_days_spin, settings.duration_days)
    _type(form.task_rate_spin, settings.dynamics_task_rate_s)
    _type(form.record_interval_spin, settings.record_interval_s)
    _pick(form.integrator_combo, settings.integrator)
    _pick(form.space_weather_source_combo, want.space_weather.source)
    _pick(form.atmosphere_model_combo, want.space_weather.atmosphere_model)


def _devices(devices, wanted) -> None:
    for item in wanted:
        devices.add_button.click()
        form = devices.inline.form
        _pick(form.kind_combo, item.kind)
        form.name_edit.setText(item.name)
        for key, (spec, box, field) in form.param_form.fields.items():
            if box is not None:
                box.setChecked(key in item.params)
            if key not in item.params:
                assert box is not None, f"{item.kind}: {key} cannot be left out"
                continue
            value = item.params[key]
            if isinstance(value, list):
                for axis, component in zip(form.param_form.vector_boxes[key], value):
                    _type(axis, component)
            elif isinstance(value, str):
                _pick(field, value)
            else:  # the form shows a rate of the file in rad/s as deg/s
                _type(field, math.degrees(value) if key == "gyro_noise_rad_s" else value)
        devices.inline.flush()


def _spacecraft(form, want) -> None:
    orbit, power, link, nav = form.orbit_widget, want.power, want.rf_link, want.navigation_error
    form.name_edit.setText(want.name)
    for box, value in ((orbit.sma_km, want.orbit.semi_major_axis_km), (orbit.inc_deg, want.orbit.inclination_deg),
                       (orbit.raan_deg, want.orbit.raan_deg), (orbit.ecc, want.orbit.eccentricity)):
        _type(box, value)
    form.enable_drag_check.setChecked(want.enable_drag)
    form.enable_srp_check.setChecked(want.enable_srp)
    for box, value in ((form.drag_coeff, want.drag_coeff), (form.drag_area_m2, want.drag_area_m2),
                       (form.srp_coeff, want.srp_coeff), (form.srp_area_m2, want.srp_area_m2)):
        _type(box, value)
    _devices(form.sensor_list, want.sensors)
    _devices(form.actuator_list, want.actuators)
    _pick(form.fsw_mode_combo, want.fsw_mode)
    for box, value in zip((form.sigma1, form.sigma2, form.sigma3), want.sigma_bn_init):
        _type(box, value)
    for box, value in zip((form.omega1, form.omega2, form.omega3), want.omega_bn_b_init_rad_s):
        _type(box, math.degrees(value))
    form.navigation_error_group.setChecked(True)
    for channel, boxes in form.nav_spins.items():
        for box, value in zip(boxes, nav.channel(channel)):
            _type(box, value)
    form.nav_seed.setValue(nav.seed)
    form.power_group.setChecked(True)
    for box, value in ((form.panel_area_m2, power.panel_area_m2), (form.panel_efficiency, power.panel_efficiency),
                       (form.bus_idle_power_w, power.bus_idle_power_w), (form.battery_capacity_wh, power.battery_capacity_wh),
                       (form.battery_initial_soc, power.battery_initial_soc),
                       *zip((form.panel_normal_x, form.panel_normal_y, form.panel_normal_z), power.panel_normal_b)):
        _type(box, value)
    form.rf_link_group.setChecked(True)
    for box, value in ((form.tx_power_w, link.tx_power_w), (form.frequency_ghz, link.frequency_hz / 1.0e9),
                       (form.data_rate_mbps, link.data_rate_bps / 1.0e6), (form.tx_antenna_gain_dbi, link.tx_antenna_gain_dbi),
                       (form.rf_implementation_loss_db, link.implementation_loss_db),
                       (form.required_ebno_db, link.required_ebno_db)):
        _type(box, value)
    form.data_handling_group.setChecked(True)
    _type(form.dh_capacity_gbit, want.data_handling.storage_capacity_gbit)
    _type(form.dh_transmitter_power_w, want.data_handling.transmitter_power_w)
    camera = want.data_handling.instruments[0]
    while form.dh_instruments.table.rowCount():
        form.dh_instruments.remove_button.click()
    form.dh_instruments.add_button.click()
    for column, text in enumerate((camera.name, f"{camera.data_rate_bps / 1.0e3:g}", f"{camera.power_w:g}",
                                   f"{camera.initial_data_gbit:g}")):
        form.dh_instruments.table.item(0, column).setText(text)


def _station(form, want) -> None:
    form.name_edit.setText(want.name)
    for box, value in ((form.lat_deg, want.latitude_deg), (form.lon_deg, want.longitude_deg),
                       (form.alt_km, want.altitude_m / 1.0e3), (form.min_elev_deg, want.min_elevation_deg),
                       (form.rx_antenna_gain_dbi, want.rx_antenna_gain_dbi),
                       (form.system_noise_temp_k, want.system_noise_temp_k)):
        _type(box, value)


def _modes(page, want) -> None:
    for mode in want.modes:
        page.modes.add_button.click()
        _cells(page.modes.table, page.modes.table.row_count() - 1, name=mode.name, fsw_mode=mode.fsw_mode)
    for change in want.transitions:
        page.transitions.add_button.click()
        _cells(page.transitions.table, page.transitions.table.row_count() - 1, from_mode=change.from_mode,
               to_mode=change.to_mode, signal=change.signal, test=change.test, value=change.value, hold_s=change.hold_s)
    assert page.apply(), page.bar.message.text()


def _body(form, monkeypatch) -> None:
    """3D model › Choose another satellite...: the body only, so what was typed stays."""
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    def accept(dialog) -> int:
        satellite = BY_KEY["body-cells-150"]
        dialog.choose(satellite.key, next(k for k, variant in enumerate(satellite.variants) if variant.source == "56"))
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(SatelliteGalleryDialog, "exec", accept)
    form.choose_satellite_button.click()


def _messages(page, want, qtbot) -> None:
    """The messages are chosen from the list that the app offers: no name has to be known."""
    page.list_button.click()
    qtbot.waitUntil(lambda: page._worker is None, timeout=120_000)
    for message in want.messages:
        assert message.message in page._names(), page.bar.message.text()
        page.messages.add_button.click()
        _cells(page.messages.table, page.messages.table.row_count() - 1, message=message.message,
               interval_s="" if message.interval_s is None else message.interval_s, sent="yes" if message.sent else "no")
    assert page.apply(), page.bar.message.text()


def test_template_56_is_made_again_from_an_empty_scenario(window, qtbot, monkeypatch):
    """Each value of the template is there again, bit for bit."""
    want = api.load(api.template("56_flight_software_modes_with_cfs"))
    editor, craft = window.scenario_editor, want.spacecraft[0]
    modes, bus = window.software_workspace.modules_page.body, editor.cfs_editor.body
    for body in (modes, bus, editor.ground_link_editor.body):
        assert not body.isEnabled() and "needs a spacecraft first" in body.waits.text(), "the page says what it waits for"
        assert body.waits.isEnabled() and not body.waits.isHidden()
    _general_and_environment(editor, want)
    _show(editor, editor.ground_station_item)
    editor.ground_station_list.add_button.click()
    editor.show_station(0)
    _station(editor._station_nodes[0].form, want.ground_stations[0])
    _show(editor, editor.spacecraft_item)
    editor.spacecraft_list.add_button.click()
    assert not modes.isEnabled() and "give one its FSW mode" in modes.waits.text()
    editor.show_spacecraft(0)
    form = editor._spacecraft_nodes[0].form
    form.build_sections()
    _spacecraft(form, craft)
    editor.flush_forms()
    _body(form, monkeypatch)
    qtbot.waitUntil(lambda: editor.spacecraft_list.to_list()[0].dry_mass_kg == craft.dry_mass_kg, timeout=5000)
    window._show_page(window.software_workspace)
    _modes(window.software_workspace.modules_page, craft.flight_software)
    _show(editor, editor.cfs_item)
    assert modes.waits.isHidden() and bus.waits.isHidden()
    _messages(editor.cfs_editor, craft.cfs, qtbot)
    made = editor.to_scenario()
    left = [(path, old, new) for _record, _field, path, old, new in diff(made, want) if path not in ("scenario_id", "presets")]  # what the app notes on its own
    assert left == []
