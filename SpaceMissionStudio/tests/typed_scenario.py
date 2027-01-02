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
"""Types a scenario into the window as a user does, for the tests that make
a template again from an empty scenario (File › New scenario, then page by
page; no JSON). Each step takes the template's own values as ``want``."""

from __future__ import annotations

import math

from PySide6.QtCore import Qt

from spacemissionstudio.engine.satellite_gallery import BY_KEY


def type_in(box, value) -> None:
    """The number typed into a spin box, whole: what its decimals would cut shows as a difference."""
    box.lineEdit().setText(f"{value!r}")
    box.interpretText()
    box.editingFinished.emit()


def pick(combo, value) -> None:
    index = max(combo.findData(value), combo.findText(value))
    assert index >= 0, f"{value} is not offered: {[combo.itemText(k) for k in range(combo.count())]}"
    combo.setCurrentIndex(index)


def cells(table, row: int, **texts) -> None:
    for name, text in texts.items():
        table.set_cell(row, table.column(name), str(text))


def new_window(qtbot, monkeypatch):
    """The app's window with an empty scenario. What it asks is answered with Discard."""
    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    found = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(found)
    found.commands.action("file.new").trigger()
    return found


def show(editor, item) -> None:
    editor.page_tree.tree.setCurrentItem(item)


def general_and_environment(editor, want) -> None:
    editor.name_edit.setText(want.name)
    pick(editor.simulation_mode_combo, want.simulation_mode)
    editor.epoch_edit.setText(want.epoch_utc)
    editor.description_edit.setPlainText(want.description)
    show(editor, editor.environment_item)
    form, settings = editor._environment_form, want.sim_settings
    form.enable_harmonics_check.setChecked(True)
    form.central_body_degree_spin.setValue(want.gravity.central_body_degree)
    form.albedo_check.setChecked(want.gravity.albedo)
    for row in range(form.third_body_list.count()):
        item = form.third_body_list.item(row)
        named = item.data(Qt.ItemDataRole.UserRole) or item.text().lower()
        item.setCheckState(Qt.CheckState.Checked if named in want.gravity.third_body_perturbers else Qt.CheckState.Unchecked)
    type_in(form.duration_days_spin, settings.duration_days)
    type_in(form.task_rate_spin, settings.dynamics_task_rate_s)
    type_in(form.record_interval_spin, settings.record_interval_s)
    pick(form.integrator_combo, settings.integrator)
    pick(form.space_weather_source_combo, want.space_weather.source)
    pick(form.atmosphere_model_combo, want.space_weather.atmosphere_model)


def devices(devices, wanted) -> None:
    for item in wanted:
        devices.add_button.click()
        form = devices.inline.form
        pick(form.kind_combo, item.kind)
        form.name_edit.setText(item.name)
        for key, (spec, box, field) in form.param_form.fields.items():
            if box is not None:
                box.setChecked(key in item.params)
            if key not in item.params:
                assert box is not None, f"{item.kind}: {key} cannot be left out"
                continue
            in_degrees = key in ("gyro_noise_rad_s", "gyro_bias_rad_s")  # the form shows the file's rad/s as deg/s
            value = item.params[key]
            if isinstance(value, list):
                for axis, component in zip(form.param_form.vector_boxes[key], value):
                    type_in(axis, math.degrees(component) if in_degrees else component)
            elif isinstance(value, str):
                pick(field, value)
            else:
                type_in(field, math.degrees(value) if in_degrees else value)
        devices.inline.flush()


def spacecraft(form, want) -> None:
    orbit, power, link, nav = form.orbit_widget, want.power, want.rf_link, want.navigation_error
    form.name_edit.setText(want.name)
    for box, value in ((orbit.sma_km, want.orbit.semi_major_axis_km), (orbit.inc_deg, want.orbit.inclination_deg),
                       (orbit.raan_deg, want.orbit.raan_deg), (orbit.ecc, want.orbit.eccentricity)):
        type_in(box, value)
    form.enable_drag_check.setChecked(want.enable_drag)
    form.enable_srp_check.setChecked(want.enable_srp)
    for box, value in ((form.drag_coeff, want.drag_coeff), (form.drag_area_m2, want.drag_area_m2),
                       (form.srp_coeff, want.srp_coeff), (form.srp_area_m2, want.srp_area_m2)):
        type_in(box, value)
    devices(form.sensor_list, want.sensors)
    devices(form.actuator_list, want.actuators)
    pick(form.fsw_mode_combo, want.fsw_mode)
    for box, value in zip((form.sigma1, form.sigma2, form.sigma3), want.sigma_bn_init):
        type_in(box, value)
    for box, value in zip((form.omega1, form.omega2, form.omega3), want.omega_bn_b_init_rad_s):
        type_in(box, math.degrees(value))
    form.navigation_error_group.setChecked(True)
    for channel, boxes in form.nav_spins.items():
        for box, value in zip(boxes, nav.channel(channel)):
            type_in(box, value)
    form.nav_seed.setValue(nav.seed)
    form.power_group.setChecked(True)
    for box, value in ((form.panel_area_m2, power.panel_area_m2), (form.panel_efficiency, power.panel_efficiency),
                       (form.bus_idle_power_w, power.bus_idle_power_w), (form.battery_capacity_wh, power.battery_capacity_wh),
                       (form.battery_initial_soc, power.battery_initial_soc),
                       *zip((form.panel_normal_x, form.panel_normal_y, form.panel_normal_z), power.panel_normal_b)):
        type_in(box, value)
    if link is not None:
        _radio_and_data(form, want)


def _radio_and_data(form, want) -> None:
    link = want.rf_link
    form.rf_link_group.setChecked(True)
    for box, value in ((form.tx_power_w, link.tx_power_w), (form.frequency_ghz, link.frequency_hz / 1.0e9),
                       (form.data_rate_mbps, link.data_rate_bps / 1.0e6), (form.tx_antenna_gain_dbi, link.tx_antenna_gain_dbi),
                       (form.rf_implementation_loss_db, link.implementation_loss_db),
                       (form.required_ebno_db, link.required_ebno_db)):
        type_in(box, value)
    form.data_handling_group.setChecked(True)
    type_in(form.dh_capacity_gbit, want.data_handling.storage_capacity_gbit)
    type_in(form.dh_transmitter_power_w, want.data_handling.transmitter_power_w)
    camera = want.data_handling.instruments[0]
    while form.dh_instruments.table.rowCount():
        form.dh_instruments.remove_button.click()
    form.dh_instruments.add_button.click()
    for column, text in enumerate((camera.name, f"{camera.data_rate_bps / 1.0e3:g}", f"{camera.power_w:g}",
                                   f"{camera.initial_data_gbit:g}")):
        form.dh_instruments.table.item(0, column).setText(text)


def choose_body(form, monkeypatch, source: str) -> None:
    """3D model › Choose another satellite...: the body only, so what was typed stays."""
    from spacemissionstudio.gui.satellite_gallery_dialog import SatelliteGalleryDialog

    def accept(dialog) -> int:
        satellite = BY_KEY["body-cells-150"]
        dialog.choose(satellite.key, next(k for k, variant in enumerate(satellite.variants) if variant.source == source))
        dialog.accept()
        return dialog.result()

    monkeypatch.setattr(SatelliteGalleryDialog, "exec", accept)
    form.choose_satellite_button.click()
