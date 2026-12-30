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
"""The sections of the spacecraft form that are C++ pages (``cpp/pages``,
decision CPP-12): Mass and drag, Attitude, Navigation, Power, Communications, and
Orbit control and propulsion.

:func:`build` puts a section's page into the form and gives the form its
fields under the names that the form's own fields have, so everything else
in ``spacecraft_editor.py`` works with both: what it reads, what it locks,
what it marks. A few parts stay this app's own widgets, in the places that
the page keeps for them."""

from __future__ import annotations

import copy
from dataclasses import MISSING, asdict, fields, is_dataclass

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..schema.scenario import (
    ActuatorConfig, AttitudeEntryConfig, AttitudeTargetConfig, ControlDesignConfig, FacetConfig, HingedSegmentConfig,
    InstrumentConfig, PropellantBudgetConfig, RoeTargetConfig, SensorConfig, SlidingSegmentConfig, SloshConfig,
    SolarArrayConfig, SpacecraftConfig, SUPPORTED_ACTUATOR_KINDS,
    SUPPORTED_SENSOR_KINDS,
)
from .. import page_values
from ..engine import control_gains
from . import native_devices, native_pages, native_params, pointing_modes
from .attitude_timeline_editor import default_entry
from .native_params import NativeParams
from .display_units import RAD_TO_DEG, set_file_value

# title of the section: (the C++ page, {field of the page: the form's attribute, beside the form's _FIELD_PATHS})
_PAGES = {
    "Mass and drag": ("spacecraft.mass", {
        "enable_gravity_gradient": "gravity_gradient_check", "facet_shadowing": "facet_shadowing_check",
        "earth_radiation_pressure": "earth_radiation_pressure_check", "facets group": "facet_group",
        "arms group": "arms_group"}),
    "Sensors and actuators": ("spacecraft.devices", {"sensors": "sensor_list", "actuators": "actuator_list"}),
    "Attitude": ("spacecraft.attitude", {"fsw_mode hint": "fsw_hint_label"}),
    "Navigation": ("spacecraft.navigation", {
        "optical_navigation.resolution_px[]": "on_resolution_px",
        "optical_navigation.camera_mrp_cb[]": "on_camera_mrp_cb",
        "landmark_navigation.resolution_px[]": "ln_resolution_px",
        "landmark_navigation.camera_mrp_cb[]": "ln_camera_mrp_cb"}),
    "Power": ("spacecraft.power", {
        "solar_arrays group": "solar_array_group", "slosh group": "slosh_group", "budgets group": "budgets_group",
        "budgets.equipment": "budgets_items", "budgets.modes": "budgets_modes", "budgets.buses": "budgets_buses",
        "budgets.version": "budgets_version"}),
    "Communications": ("spacecraft.communications", {
        "rf_link.antenna_beamwidth_deg?": "rf_beamwidth_check", "rf_link.antenna_boresight_b?": "rf_boresight_check",
        "rf_link.antenna_boresight_b[]": "_rf_boresight_row", "rf_link.antenna_pattern hint": "rf_pattern_hint",
        "comms_pointing.sun_pointing_axis_b?": "cp_sun_axis_default_check"}),
    "Orbit control and propulsion": ("spacecraft.propulsion", {
        "phasing_keeping.chief_spacecraft": "pk_chief_combo",
        "roe_formation.chief_spacecraft": "roe_chief_spacecraft_combo",
        "roe_formation.tolerance_m[]": "roe_tolerance_m"}),
}
# numbers side by side: the form's attribute, their path, how many
_SIDE_BY_SIDE = (("on_resolution_spins", "optical_navigation.resolution_px", 2),
                 ("on_camera_mrp_spins", "optical_navigation.camera_mrp_cb", 3),
                 ("ln_resolution_spins", "landmark_navigation.resolution_px", 2),
                 ("ln_camera_mrp_spins", "landmark_navigation.camera_mrp_cb", 3),
                 ("roe_tolerance_spins", "roe_formation.tolerance_m", 4))


def build(form, title: str, tab: QWidget, field_paths: dict[str, str]) -> bool:
    """Fills ``tab``, the section ``title`` of the spacecraft ``form``, with
    its C++ page. False: this installation has no C++ pages, or none for
    the section, or the record has a number that no page can take."""
    if title not in _PAGES or native_pages.library() is None:
        return False
    name, named = _PAGES[title]
    page = native_pages.NativePage(name, {"otherSpacecraft": form._other_spacecraft_names,
                                          "groundStations": form._ground_station_names,
                                          **(_OFFERS[title](form) if title in _OFFERS else {})})
    try:
        page.load(_record(form, page.paths()))
    except ValueError:
        return False
    layout = QVBoxLayout(tab)
    layout.addWidget(page)
    has = set(page.paths())
    for attribute, path in {**field_paths, **{attribute: path for path, attribute in named.items()}}.items():
        if path in has:
            setattr(form, attribute, page.field(path))
    for attribute, path, count in _SIDE_BY_SIDE:
        if path in has:
            setattr(form, attribute, [page.field(f"{path}[{k}]") for k in range(count)])
    _FILL[title](form, page)
    return True


def _record(form, paths: list[str]) -> dict:
    """The part of the form's spacecraft that a page with the fields
    ``paths`` shows, as the scenario file writes it. A new spacecraft has the
    defaults and what ``form._fresh`` gives it (the stock 3D model's mass)."""
    shown = {path.split(".")[0].split("[")[0] for path in paths}
    record = {}
    for item in fields(SpacecraftConfig):
        if item.name not in shown:
            continue
        if form._init_config is not None:
            value = getattr(form._init_config, item.name)
        elif item.name in form._fresh:
            value = form._fresh[item.name]
        elif item.default_factory is dict:
            value = {}
        else:
            value = item.default if item.default is not MISSING else None
        if isinstance(value, list):
            value = [asdict(entry) if is_dataclass(entry) else entry for entry in value]
        record[item.name] = asdict(value) if is_dataclass(value) else value
    return record


def _of(form, name: str):
    return getattr(form._init_config, name) if form._init_config is not None else None


def _fill_mass(form, page) -> None:
    form._new_products_label()
    page.put("products_of_inertia", form.products_label)
    form._show_products()
    form.facet_table = page.list("facets", FacetConfig)
    form.hinged_segment_table = page.list("hinged_segments", HingedSegmentConfig)
    form.sliding_segment_table = page.list("sliding_segments", SlidingSegmentConfig)


def _fill_devices(form, page) -> None:
    form.sensor_list = native_devices.attach(page, "sensors", SensorConfig)
    form.sensor_list.from_list(_of(form, "sensors") or [])
    form.actuator_list = native_devices.attach(page, "actuators", ActuatorConfig)
    form.actuator_list.from_list(_of(form, "actuators") or [])


def _device_offers(_form) -> dict:
    return {"devices": {"sensors": native_devices.kinds(tuple(SUPPORTED_SENSOR_KINDS)),
                        "actuators": native_devices.kinds(tuple(SUPPORTED_ACTUATOR_KINDS))}}


def _timeline(page) -> QWidget:
    """The group of the attitude timeline, with the methods of
    :class:`attitude_timeline_editor.AttitudeTimelineEditor`."""
    entries = page.list("attitude_timeline", lambda **entry: AttitudeEntryConfig(**entry | {
        name: AttitudeTargetConfig(**entry[name]) for name in ("primary_target", "secondary_target")}))
    group = page.field("attitude_timeline group")

    def ensure_entry() -> None:
        if not entries.to_list():
            entries.from_list([default_entry("nadir", first=True)])

    group.entries, group.set_entries, group.ensure_entry = entries.to_list, entries.from_list, ensure_entry
    group.table = entries.table
    return group


def _design(page) -> QWidget:
    """The group of the control design, with the parts of :class:`gain_design.GainDesignGroup`."""
    group = page.field("control_design")

    def to_config() -> ControlDesignConfig | None:
        design = page.record()["control_design"]
        return None if design is None else ControlDesignConfig(
            float(design["natural_frequency_hz"]), float(design["damping_ratio"]), design["inertia_axis"])

    group.to_config = to_config
    group.gains_label, group.apply_button = page.field("design gives"), page.field("apply design")
    group.stale_notes = native_pages.Readout(page, "design does not fit")
    return group


def _attitude_offers(form) -> dict:
    stations = list(form._ground_station_names)
    options = {"target_ground_station": (stations, not stations), "target_body": (pointing_modes.TARGET_BODIES, True)}
    modes = {mode or "": {"hint": hint, "template": form._fsw_default_params(mode),
                          "params": native_params.rows(pointing_modes.MODE_PARAMS.get(mode, []), options)}
             for mode, hint in pointing_modes.MODE_SUMMARIES.items()}
    for row in modes["locationPointing"]["params"]:  # exactly one target
        row["excludes"] = {"target_ground_station": "target_body",
                           "target_body": "target_ground_station"}.get(row["key"], "")
    gains = control_gains.DEFAULT_MRP_GAINS
    inertia = f"{control_gains.MRP_GAIN_REFERENCE_INERTIA_KG_M2:g} kg·m²"
    return {"modes": modes, "gains": {
        "params": native_params.rows(pointing_modes.GAIN_PARAMS),
        "tip": f"The reference gains (K {gains['K']:g}, P {gains['P']:g}, tuned for a {inertia} spacecraft) times this "
               f"spacecraft's mean inertia / {inertia}."}}


def _fill_attitude(form, page) -> None:
    for box, value in zip((form.omega1, form.omega2, form.omega3), _of(form, "omega_bn_b_init_rad_s") or [0.0] * 3):
        set_file_value(box, value, RAD_TO_DEG)  # the file's own digits, until the user changes them
    form._attitude_form = page.row_of(page.field("omega_bn_b_init_rad_s[]"))
    form.fsw_params_group, form.control_group = page.field("fsw_params group"), page.field("control_params group")
    form.fsw_param_form = NativeParams(page, "fsw_params", lambda: pointing_modes.MODE_PARAMS.get(form.fsw_mode_combo.currentData(), []),
                                       _of(form, "fsw_params") or {})
    form.fsw_reset_template_button = page.field("fsw_params").findChild(QWidget, "reset_template_button")
    form.fsw_params_legend = page.field("fsw_params").findChild(QWidget, "params_legend")
    form.timeline_editor = _timeline(page)
    form.control_param_form = NativeParams(page, "control_params", lambda: pointing_modes.GAIN_PARAMS,
                                           _of(form, "control_params") or {})
    form.control_design_group = _design(page)
    form.control_legend = native_pages.Readout(page, "gains without a tick")
    form.gain_response_table = native_pages.Readout(page, "what the gains give")
    form.gain_response_notes = native_pages.Readout(page, "notes on the gains")

    def tell_gains() -> None:
        record = page.record()
        step = form.fsw_step_provider() if form.fsw_step_provider is not None else None  # [s]
        page.tell(page_values.control_gains_values(record["control_params"], record["control_design"],
                                                   form._inertia_from_form(), step))

    form._tell_gains, form._attitude_page = tell_gains, page
    tell_gains()
    page.changed.connect(tell_gains)
    for box in (form.ixx, form.iyy, form.izz):
        box.valueChanged.connect(form._show_default_gains)
    form.mmm_wheel_speed_biases = page.list("magnetic_momentum_management.wheel_speed_biases_rad_s")
    form._follow_wheels(_of(form, "magnetic_momentum_management"))
    form._refresh_fsw_hint()
    form._new_controller_group()
    page.put("controller group", form.controller_group)
    form._show_control_groups()


def _fill_navigation(form, page) -> None:
    form.nav_spins = {}
    for channel, _label, unit, _maximum in form._NAV_ROWS:
        suffix = unit.replace("/", "_")
        form.nav_spins[channel] = tuple(page.field(f"navigation_error.{channel}_{part}_{suffix}")
                                        for part in ("step", "bound"))


def _fill_power(form, page) -> None:
    form._new_power_needs_attitude()
    page.put("simulation_mode", form.power_needs_attitude)
    form.power_needs_attitude.setVisible(form._orbit_only)
    form.solar_array_table = page.list("solar_arrays", SolarArrayConfig)
    form.slosh_table = page.list("slosh", SloshConfig)


def _fill_communications(form, page) -> None:
    link = _of(form, "rf_link")
    form._rf_antenna_mount = copy.deepcopy(link.antenna_mount) if link is not None else None
    form.rf_gain_table = page.list("rf_link.antenna_gain_table")
    form.dh_instruments = page.list("data_handling.instruments", InstrumentConfig)
    form.comms_pointing_group.toggled.connect(form._refresh_fsw_hint)
    form._refresh_fsw_hint()


def _budget(page) -> QWidget:
    """The group of the propellant budget, with the fields and the methods of :class:`budget_widget.BudgetInputsGroup`."""
    from .budget_widget import BudgetInputsGroup

    group = page.field("propellant_budget")
    fields = {name: page.field(f"propellant_budget.{name}") for name in BudgetInputsGroup.FIELD_WIDGETS}
    for name, attribute in BudgetInputsGroup.FIELD_WIDGETS.items():
        setattr(group, attribute, fields[name])

    def to_config() -> PropellantBudgetConfig | None:
        record = page.record()["propellant_budget"]
        return None if record is None else PropellantBudgetConfig(
            **{name: float(value) if type(value) is int else value for name, value in record.items()})

    group.field_widget, group.to_config = fields.get, to_config
    return group


def _fill_propulsion(form, page) -> None:
    form.pk_target_separations = page.list("phasing_keeping.target_separation_km")
    form.roe_targets = page.list("roe_formation.targets", RoeTargetConfig)
    form.budget_group = _budget(page)


_FILL = {"Sensors and actuators": _fill_devices, "Attitude": _fill_attitude, "Mass and drag": _fill_mass, "Navigation": _fill_navigation, "Power": _fill_power,
         "Communications": _fill_communications, "Orbit control and propulsion": _fill_propulsion}
_OFFERS = {"Attitude": _attitude_offers, "Sensors and actuators": _device_offers}
