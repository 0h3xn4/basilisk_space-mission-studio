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

"""Spacecraft list + per-spacecraft editor dialog.

Phase 1 scope note (superseded): editing used to only touch the fields
``engine.service.SimulationService`` consumed at the time (name, orbit,
dry mass, inertia, initial attitude/rate) and silently DROPPED
``sensors``/``actuators``/``fsw_mode``/``fsw_params``/``control_params``
on every edit -- ``to_dataclass()`` built a brand new ``SpacecraftConfig``
without passing them through. That was fine as long as nothing set them
(no Phase 1 editor did), but it was a latent bug the moment anything else
did (a hand-edited scenario file, or this Phase 2 editor itself re-editing
a spacecraft). Fixed now: ``to_dataclass()`` takes the ORIGINAL config (if
editing one) and carries those fields through unless this dialog's own
sensor/actuator/FSW editors changed them.

drag/SRP are still not editable here -- there is deliberately no UI for
them yet, same reasoning as before -- even though ``engine.service`` DOES
now wire them up (Phase 4; see that module's docstring). ``to_dataclass()``
carries ``enable_drag``/``drag_coeff``/``drag_area_m2``/``enable_srp``/
``srp_coeff``/``srp_area_m2`` through from the original config the same
way it does sensors/actuators/fsw_mode, so editing a spacecraft with these
already set (e.g. from a hand-edited scenario file) doesn't silently reset
them -- that was a real bug (found by audit, no editor ever existed to
trigger it in the GUI itself) fixed at the same time this paragraph was
corrected.
"""

from __future__ import annotations

import copy
import dataclasses
import math
import re
import typing
from types import SimpleNamespace

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..engine import control_gains
from ..schema.scenario import (
    ActuatorConfig,
    DEFAULT_PANEL_EFFICIENCY,
    CommsPointingConfig,
    ConstantThrustConfig,
    DataHandlingConfig,
    DetumbleConfig,
    FuelTankConfig,
    GeoStationKeepingConfig,
    LibrationStationKeepingConfig,
    InstrumentConfig,
    LandmarkNavigationConfig,
    MagneticMomentumManagementConfig,
    MomentumDumpingConfig,
    NavigationErrorConfig,
    OpticalNavigationConfig,
    OrbitIC,
    PhasingKeepingConfig,
    PowerConfig,
    RFLinkConfig,
    RoeFormationConfig,
    RoeTargetConfig,
    ScenarioValidationError,
    SensorConfig,
    SpacecraftConfig,
    StationKeepingConfig,
    SUPPORTED_ACTUATOR_KINDS,
    SUPPORTED_SENSOR_KINDS,
    SUPPORTED_THRUST_FRAMES,
)
from .attitude_timeline_editor import AttitudeTimelineEditor
from .data_handling_editor import GainTableWidget, InstrumentTableWidget
from .roe_formation_editor import RoeTargetTableWidget
from .facet_editor import FacetTableWidget
from .controller_choice import ControllerGroup
from .gain_design import GainDesignGroup
from .arms_editor import HingedSegmentTableWidget, SlidingSegmentTableWidget
from .slosh_editor import SloshTableWidget
from .solar_array_editor import SolarArrayTableWidget
from .field_text import field_title, labelled, mode_label
from .field_paths import own_tag, tag, tag_fields
from .feedback import (ProblemBanner, bring_into_view, clear_field_error, clear_invalid, clear_on_edit,
                       mark_invalid, report, show_dialog_error, show_field_error, show_toast)
from .number_list import NumberListEditor
from .orbit_ic_widget import ANOMALY_LABELS, ORBIT_TYPE_LABELS, OrbitIcWidget
from .param_form import ParamForm
from .problem_location import SPACECRAFT, locate
from .sensor_actuator_editor import SensorActuatorListWidget
from .theme import PAGE_INSET, set_role
from . import pointing_modes, spacecraft_native_pages, units
from .display_units import RAD_TO_DEG, file_value, set_file_value
from .value_sheet import NoteList, ValueSheet, ValueTable
from .widgets import (ComboBox, EmptyStack, EmptyState, precise_spin, SpinBox, TabWidget, connect_while_alive,
                      NUMBER_FIELD_MAX_WIDTH_PX, finish_form, flow_row, set_off_reason)

_FSW_MODE_NONE_LABEL = "(none – no attitude control)"


def _spin(minimum: float, maximum: float, decimals: int = 4, step: float = 1.0, value: float = 0.0) -> QDoubleSpinBox:
    return precise_spin(minimum, maximum, value, decimals=decimals, step=step)


def _scrollable(content: QWidget) -> QScrollArea:
    """Wraps a tab page in its own scroll area. Without this, a
    QTabWidget sizes EVERY tab to fit whichever tab page is tallest (a
    well-known Qt behavior -- its internal QStackedWidget's size hint is
    the max across all pages, not just the current one), so one busy tab
    (the old "Power / propulsion / link budget", with five stacked group
    boxes) forced every other tab -- including the old "Orbit / mass",
    whose own content was a third the height -- to render with a huge dead-space gap
    at the bottom of its group box. Each tab scrolling independently
    fixes that and keeps the dialog itself from growing unreasonably
    tall, same reasoning as ``gui.scenario_editor.ScenarioEditorWidget``'s
    own top-level QScrollArea.
    """
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setWidget(content)
    return scroll


def _tab_page(tabs: TabWidget, title: str, index: int = -1) -> QWidget:
    """A new tab ``title`` (at ``index``, else last): an empty page in its
    scroll area (see :func:`_scrollable`), placed before it is filled. A
    page filled first and placed after is restyled whole each time it
    moves (into the scroll area, then into the tabs): 270 ms for this
    dialog's pages (UI overhaul M9)."""
    page = QWidget()
    tabs.insertTab(index, _scrollable(page), title)
    return page


# Where SpacecraftEditorDialog.field_widget finds a field (docs/ux-audit.md
# U-12). Sections' widgets carry these prefixes; the table lists the rest.
_ORBIT_WIDGETS = {"type": "type_combo", "semi_major_axis_km": "sma_km", "eccentricity": "ecc",
                  "inclination_deg": "inc_deg", "raan_deg": "raan_deg", "arg_periapsis_deg": "aop_deg",
                  "anomaly_type": "anomaly_type_combo", "true_anomaly_deg": "anomaly_deg",
                  "mean_anomaly_deg": "anomaly_deg", "position_km": "pos_x_km", "velocity_km_s": "vel_x_km_s",
                  "tle_line1": "tle_line1", "tle_line2": "tle_line2"}
_SECTION_PREFIXES = {"station_keeping": "sk_", "geo_station_keeping": "geo_", "libration_station_keeping": "lsk_",
                     "comms_pointing": "cp_",
                     "constant_thrust": "ct_", "phasing_keeping": "pk_", "roe_formation": "roe_", "momentum_dumping": "md_",
                     "optical_navigation": "on_", "landmark_navigation": "ln_",
                     "magnetic_momentum_management": "mmm_", "detumble": "det_", "fuel_tank": "ft_", "rf_link": "rf_",
                     "data_handling": "dh_", "budgets": "budgets_", "control_design": "gd_"}
_FIELD_WIDGETS = {"name": "name_edit", "libration_station_keeping.maneuver_interval_days": "lsk_interval_days", "attitude_timeline": "timeline_editor", "propellant_budget": "budget_group", "inertia_kg_m2": "ixx", "center_of_mass_b_m": "com_x", "sigma_bn_init": "sigma1",
                  "omega_bn_b_init_rad_s": "omega1", "enable_gravity_gradient": "gravity_gradient_check",
                  "facets": "facet_table", "solar_arrays": "solar_array_table", "slosh": "slosh_table", "sensors": "sensor_list",
                  "hinged_segments": "hinged_segment_table", "sliding_segments": "sliding_segment_table",
                  "actuators": "actuator_list", "model": "open_model_button", "fsw_params": "fsw_param_form",
                  "control_params": "control_param_form",
                  # Its further modes are edited in Software › Modules and modes, which is off while the scenario does
                  # not validate: a problem of the section leads to the choice of the controller.
                  "flight_software": "controller_combo",
                  "power.panel_normal_b": "panel_normal_x", "rf_link.frequency_hz": "frequency_ghz",
                  "rf_link.data_rate_bps": "data_rate_mbps", "rf_link.tx_power_w": "tx_power_w",
                  "rf_link.tx_antenna_gain_dbi": "tx_antenna_gain_dbi",
                  "rf_link.antenna_beamwidth_deg": "rf_beamwidth_deg", "rf_link.antenna_pattern": "rf_pattern_combo",
                  "rf_link.required_ebno_db": "required_ebno_db",
                  "data_handling.storage_capacity_gbit": "dh_capacity_gbit",
                  "data_handling.instruments": "dh_instruments",
                  "rf_link.antenna_front_to_back_db": "rf_front_to_back_db",
                  "geo_station_keeping.target_longitude_deg": "geo_longitude_deg",
                  "geo_station_keeping.longitude_deadband_deg": "geo_deadband_deg",
                  "phasing_keeping.max_delta_semi_major_axis_km": "pk_max_delta_sma_km",
                  "fuel_tank.propellant_mass_kg": "ft_propellant_mass",
                  "fuel_tank.max_propellant_mass_kg": "ft_max_propellant_mass"}
_TOP_FIELDS = frozenset(f.name for f in dataclasses.fields(SpacecraftConfig))  # what a code may start with


# The editor's tabs, in order: one subject each (workspaces review W0-1,
# WK-01), so a workspace can borrow a subject's section whole. The Scenario
# Editor's tree shows each as a node under the spacecraft (its sections)
# before the form is built.
TAB_TITLES = ("Orbit", "Orbit control and propulsion", "Mass and drag", "Attitude", "Sensors and actuators",
              "Navigation", "Power", "Communications", "3D model", "Thermal model")
THERMAL_TAB = "Thermal model"  # the thermal model's own section (thermal review TH-02): a node of the tree too
SWITCH_TO_ATTITUDE = "Switch to Full attitude"
_ATTITUDE_TABS = ("Attitude", "Sensors and actuators")  # hidden in orbit_only mode


def tab_titles(simulation_mode: str | None) -> list[str]:
    """The tabs the editor shows in ``simulation_mode``."""
    return [title for title in TAB_TITLES if simulation_mode != "orbit_only" or title not in _ATTITUDE_TABS]


class ModelSummary(QWidget):
    """The 3D model tab's summary: what the model gives as a sheet (parts,
    mass, centre of mass, facets), its problems as warnings, and whether
    the spacecraft's values still match it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        self.state_label = QLabel()
        self.state_label.setWordWrap(True)
        column.addWidget(self.state_label)
        self.sheet = ValueSheet()
        # The note names every part: it wraps, so a model of many parts
        # does not widen the page (template 38 has 11).
        self.sheet.note_label.setWordWrap(True)
        column.addWidget(self.sheet)
        self.problems = NoteList("warning")
        column.addWidget(self.problems)

    def show_text(self, text: str) -> None:
        """No model: one line, nothing else."""
        self.state_label.setText(text)
        set_role(self.state_label, tone="secondary")
        self.sheet.set_rows([])
        self.sheet.note_label.setVisible(False)
        self.problems.set_notes([])

    def show_model(self, rows, note: str, problems: list[str], state: str, stale: bool) -> None:
        self.state_label.setText(state)
        set_role(self.state_label, tone="caution" if stale else "secondary")
        self.sheet.set_rows(rows)
        self.sheet.note_label.setText(note)
        self.sheet.note_label.setVisible(bool(note))
        self.problems.set_notes(problems)

    def text(self) -> str:
        return "\n".join(part for part in (self.state_label.text(), self.sheet.text(), self.problems.text()) if part)


# The scenario field each widget edits, relative to the spacecraft (the
# Scenario editor's page is the scope ``spacecraft[i]``; gui.field_paths,
# slice TR-R1a-19). A table or list edits its whole list; a checkable
# group its optional record.
_FIELD_PATHS = {
    "name_edit": "name",
    "ixx": "inertia_kg_m2[0]",
    "iyy": "inertia_kg_m2[4]",
    "izz": "inertia_kg_m2[8]",
    "fsw_mode_combo": "fsw_mode",
    "timeline_editor": "attitude_timeline",
    "cp_ground_station_combo": "comms_pointing.target_ground_station",
    "cp_sun_axis_default_check": "comms_pointing.sun_pointing_axis_b",
    "cp_sun_axis_x": "comms_pointing.sun_pointing_axis_b[0]",
    "cp_sun_axis_y": "comms_pointing.sun_pointing_axis_b[1]",
    "cp_sun_axis_z": "comms_pointing.sun_pointing_axis_b[2]",
    "frequency_ghz": "rf_link.frequency_hz",
    "data_rate_mbps": "rf_link.data_rate_bps",
    "rf_beamwidth_check": "rf_link.antenna_beamwidth_deg",
    "rf_gain_table": "rf_link.antenna_gain_table",
    "rf_boresight_check": "rf_link.antenna_boresight_b",
    "rf_boresight_x": "rf_link.antenna_boresight_b[0]",
    "rf_boresight_y": "rf_link.antenna_boresight_b[1]",
    "rf_boresight_z": "rf_link.antenna_boresight_b[2]",
    "dh_instruments": "data_handling.instruments",
    "mmm_wheel_speed_biases": "magnetic_momentum_management.wheel_speed_biases_rad_s",
    "nav_seed": "navigation_error.seed",
    "nav_blinded_drift": "navigation_error.blinded_drift_deg_h",
    "facet_table": "facets",
    "remove_model_button": "model",
    "solar_array_table": "solar_arrays",
    "slosh_table": "slosh",
    "hinged_segment_table": "hinged_segments",
    "sliding_segment_table": "sliding_segments",
    "dry_mass_kg": "dry_mass_kg",
    "com_x": "center_of_mass_b_m[0]",
    "com_y": "center_of_mass_b_m[1]",
    "com_z": "center_of_mass_b_m[2]",
    "sigma1": "sigma_bn_init[0]",
    "sigma2": "sigma_bn_init[1]",
    "sigma3": "sigma_bn_init[2]",
    "omega1": "omega_bn_b_init_rad_s[0]",
    "omega2": "omega_bn_b_init_rad_s[1]",
    "omega3": "omega_bn_b_init_rad_s[2]",
    "rf_link_group": "rf_link",
    "tx_power_w": "rf_link.tx_power_w",
    "tx_antenna_gain_dbi": "rf_link.tx_antenna_gain_dbi",
    "rf_implementation_loss_db": "rf_link.implementation_loss_db",
    "required_ebno_db": "rf_link.required_ebno_db",
    "rf_beamwidth_deg": "rf_link.antenna_beamwidth_deg",
    "rf_pattern_combo": "rf_link.antenna_pattern",
    "rf_front_to_back_db": "rf_link.antenna_front_to_back_db",
    "data_handling_group": "data_handling",
    "dh_capacity_gbit": "data_handling.storage_capacity_gbit",
    "dh_transmitter_power_w": "data_handling.transmitter_power_w",
    "station_keeping_group": "station_keeping",
    "sk_target_altitude_km": "station_keeping.target_altitude_km",
    "sk_deadband_km": "station_keeping.deadband_km",
    "sk_thrust_n": "station_keeping.thrust_n",
    "sk_isp_s": "station_keeping.isp_s",
    "sk_propellant_kg": "station_keeping.propellant_kg",
    "sk_eclipse_sunlit_threshold": "station_keeping.eclipse_sunlit_threshold",
    "sk_min_on_time_s": "station_keeping.min_on_time_s",
    "sk_eccentricity_neutral_check": "station_keeping.eccentricity_neutral_burns",
    "geo_station_keeping_group": "geo_station_keeping",
    "geo_longitude_deg": "geo_station_keeping.target_longitude_deg",
    "geo_deadband_deg": "geo_station_keeping.longitude_deadband_deg",
    "geo_inclination_max_deg": "geo_station_keeping.inclination_max_deg",
    "geo_thrust_n": "geo_station_keeping.thrust_n",
    "geo_isp_s": "geo_station_keeping.isp_s",
    "geo_propellant_kg": "geo_station_keeping.propellant_kg",
    "libration_station_keeping_group": "libration_station_keeping",
    "lsk_thrust_n": "libration_station_keeping.thrust_n",
    "lsk_isp_s": "libration_station_keeping.isp_s",
    "lsk_propellant_kg": "libration_station_keeping.propellant_kg",
    "lsk_min_delta_v_m_s": "libration_station_keeping.min_delta_v_m_s",
    "lsk_interval_days": "libration_station_keeping.maneuver_interval_days",
    "phasing_keeping_group": "phasing_keeping",
    "pk_reconfiguration_interval_days": "phasing_keeping.reconfiguration_interval_days",
    "pk_tolerance_fraction": "phasing_keeping.tolerance_fraction",
    "pk_restore_tolerance_fraction": "phasing_keeping.restore_tolerance_fraction",
    "pk_correction_window_days": "phasing_keeping.correction_window_days",
    "pk_max_drift_days": "phasing_keeping.max_drift_days",
    "pk_max_delta_sma_km": "phasing_keeping.max_delta_semi_major_axis_km",
    "pk_control_law_combo": "phasing_keeping.control_law",
    "pk_mean_oe_gain": "phasing_keeping.mean_oe_gain",
    "pk_hill_position_gain": "phasing_keeping.hill_position_gain",
    "pk_hill_velocity_gain": "phasing_keeping.hill_velocity_gain",
    "roe_formation_group": "roe_formation",
    "roe_control_law_combo": "roe_formation.control_law",
    "roe_correction_window_days": "roe_formation.correction_window_days",
    "roe_max_drift_m": "roe_formation.max_drift_m",
    "roe_max_burn_fraction_of_orbit": "roe_formation.max_burn_fraction_of_orbit",
    "roe_differential_drag": "roe_formation.differential_drag",
    "roe_drag_estimate_window_days": "roe_formation.drag_estimate_window_days",
    "roe_continuous_gain": "roe_formation.continuous_gain",
    "roe_target_refresh_s": "roe_formation.target_refresh_s",
    "optical_navigation_group": "optical_navigation",
    "on_field_of_view_deg": "optical_navigation.field_of_view_deg",
    "on_measurement_interval_s": "optical_navigation.measurement_interval_s",
    "on_center_noise_px": "optical_navigation.center_noise_px",
    "on_radius_noise_px": "optical_navigation.radius_noise_px",
    "on_min_radius_px": "optical_navigation.min_radius_px",
    "on_max_phase_angle_deg": "optical_navigation.max_phase_angle_deg",
    "on_initial_position_sigma_m": "optical_navigation.initial_position_sigma_m",
    "on_initial_velocity_sigma_mps": "optical_navigation.initial_velocity_sigma_mps",
    "on_process_noise_position_m": "optical_navigation.process_noise_position_m",
    "on_process_noise_velocity_mps": "optical_navigation.process_noise_velocity_mps",
    "on_seed": "optical_navigation.seed",
    "landmark_navigation_group": "landmark_navigation",
    "ln_landmark_count": "landmark_navigation.landmark_count",
    "ln_field_of_view_deg": "landmark_navigation.field_of_view_deg",
    "ln_measurement_interval_s": "landmark_navigation.measurement_interval_s",
    "ln_pixel_noise_px": "landmark_navigation.pixel_noise_px",
    "ln_min_sun_elevation_deg": "landmark_navigation.min_sun_elevation_deg",
    "ln_initial_position_sigma_m": "landmark_navigation.initial_position_sigma_m",
    "ln_initial_velocity_sigma_mps": "landmark_navigation.initial_velocity_sigma_mps",
    "ln_process_noise_mps2_per_sqrt_hz": "landmark_navigation.process_noise_mps2_per_sqrt_hz",
    "ln_seed": "landmark_navigation.seed",
    "constant_thrust_group": "constant_thrust",
    "ct_frame_combo": "constant_thrust.frame",
    "ct_dir_x": "constant_thrust.direction[0]",
    "ct_dir_y": "constant_thrust.direction[1]",
    "ct_dir_z": "constant_thrust.direction[2]",
    "ct_thrust_n": "constant_thrust.thrust_n",
    "ct_isp_s": "constant_thrust.isp_s",
    "ct_propellant_kg": "constant_thrust.propellant_kg",
    "momentum_dumping_group": "momentum_dumping",
    "md_hs_max": "momentum_dumping.hs_max",
    "md_thr_min_fire_time": "momentum_dumping.thr_min_fire_time",
    "md_max_counter_value": "momentum_dumping.max_counter_value",
    "magnetic_momentum_management_group": "magnetic_momentum_management",
    "mmm_c_gain": "magnetic_momentum_management.c_gain",
    "detumble_group": "detumble",
    "det_until_rate_deg_s": "detumble.until_rate_deg_s",
    "det_hold_s": "detumble.hold_s",
    "det_gain_n_m_s": "detumble.gain_n_m_s",
    "navigation_error_group": "navigation_error",
    "controller_combo": "flight_software.chain",
    "control_design_group": "control_design",
    "gd_natural_frequency_hz": "control_design.natural_frequency_hz",
    "gd_damping_ratio": "control_design.damping_ratio",
    "gd_inertia_axis_combo": "control_design.inertia_axis",
    "fuel_tank_group": "fuel_tank",
    "ft_propellant_mass": "fuel_tank.propellant_mass_kg",
    "ft_max_propellant_mass": "fuel_tank.max_propellant_mass_kg",
    "ft_tank_pos_x": "fuel_tank.tank_position_b_m[0]",
    "ft_tank_pos_y": "fuel_tank.tank_position_b_m[1]",
    "ft_tank_pos_z": "fuel_tank.tank_position_b_m[2]",
    "enable_drag_check": "enable_drag",
    "drag_coeff": "drag_coeff",
    "drag_area_m2": "drag_area_m2",
    "enable_srp_check": "enable_srp",
    "srp_coeff": "srp_coeff",
    "srp_area_m2": "srp_area_m2",
    "facet_shadowing_check": "facet_shadowing",
    "earth_radiation_pressure_check": "earth_radiation_pressure",
    "gravity_gradient_check": "enable_gravity_gradient",
    "power_group": "power",
    "panel_area_m2": "power.panel_area_m2",
    "panel_efficiency": "power.panel_efficiency",
    "panel_normal_x": "power.panel_normal_b[0]",
    "panel_normal_y": "power.panel_normal_b[1]",
    "panel_normal_z": "power.panel_normal_b[2]",
    "bus_idle_power_w": "power.bus_idle_power_w",
    "battery_capacity_wh": "power.battery_capacity_wh",
    "battery_initial_soc": "power.battery_initial_soc",
    "comms_pointing_group": "comms_pointing",
    "cp_boresight_x": "comms_pointing.antenna_boresight_b[0]",
    "cp_boresight_y": "comms_pointing.antenna_boresight_b[1]",
    "cp_boresight_z": "comms_pointing.antenna_boresight_b[2]",
    "cp_comms_power_w": "comms_pointing.comms_power_w",
}
# The widgets that hold a record of their own, tagged inside.
_FIELD_SCOPES = {
    "sensor_list": "sensors",
    "actuator_list": "actuators",
    "orbit_widget": "orbit",
    "budget_group": "propellant_budget",
    "model_analyses_group": "model_analyses",
    "thermal_group": "thermal",
}


def _parts_note(names: list[str], limit: int = 100) -> str:
    """"Parts: bus, wing +y, ..." with as many names as fit in about
    ``limit`` characters, then "and N more", so that a stock model's many
    parts keep the help label short."""
    shown = []
    for name in names:
        if shown and len(", ".join([*shown, name])) > limit:
            break
        shown.append(name)
    rest = len(names) - len(shown)
    return "Parts: " + ", ".join(shown) + (f" and {rest} more" if rest else "")


class SpacecraftEditorDialog(QDialog):
    """Edits one :class:`SpacecraftConfig` in place. Construct with an
    existing config to edit it, or ``None`` for a fresh default.
    """

    section_built = Signal(object)  # a section's page, once its fields exist (a page's form builds them in turn)
    # A field's value computed, or a reason asked for it (Phase 5b), with
    # its path within the spacecraft ("orbit.inclination_deg").
    value_computed = Signal(str, float, str)
    reason_requested = Signal(str)
    # An IDM-CIC import made in the 3D model editor, or an orbit read from a CCSDS OPM or OMM (its
    # ImportRecord); the scenario keeps it (gui.scenario_editor). An embedded form sends it at once, a dialog
    # when accepted (pending_imports).
    import_recorded = Signal(object)
    # An edit no field shows: the 3D model removed (Remove the model). A spacecraft's page applies it
    # as any edit (FA-25: it applied only with the next other edit).
    model_edited = Signal()
    # The Thermal model section's "Switch to Full attitude" in orbit-only mode (thermal review TH-03): a
    # spacecraft's page sets the scenario's mode; a dialog has no such button.
    attitude_mode_requested = Signal()
    satellite_save_requested = Signal()  # Save to gallery... on the 3D model page
    satellite_requested = Signal()  # Choose another satellite... (the page's own form is then built again)

    def __init__(self, config: SpacecraftConfig | None = None, parent: QWidget | None = None,
                 other_spacecraft_names: list[str] | None = None, simulation_mode: str = "full_attitude",
                 ground_station_names: list[str] | None = None, epoch_provider=None, base_dir_provider=None,
                 central_body_provider=None, embedded: bool = False, imports_provider=None, epoch_setter=None):
        super().__init__(parent)
        self._embedded = embedded
        # The scenario's import records (for a re-import), and the ones a model import and an orbit import
        # here made.
        self._imports_provider = imports_provider
        self.pending_import = None
        self.pending_orbit_import = None
        self.pending_devices_import = None  # the record of the devices an IDM-CIC import added here
        self.pending_power_import = None  # the record of the power budget values an IDM-CIC import set here
        # A page's form opens the 3D model editor through its scenario (set by gui.scenario_editor), so there is
        # one editor per spacecraft; a dialog, or a form without one, opens its own (_model_editor).
        self.model_editor_opener = None
        self._model_editor = None
        # The flight software step [s] (the scenario's integration time step), for the gains read-out; set by
        # gui.scenario_editor, None in a dialog that has no scenario.
        self.fsw_step_provider = None
        self._attitude_page = self._tell_gains = None  # its page in C++, and what shows there what the gains give
        if embedded:  # a page's form (page_tree.embed_dialog): a widget before it has children, not after
            self.setWindowFlags(Qt.WindowType.Widget)
        self.setWindowTitle("Spacecraft" if config is None else f"Spacecraft: {config.name}")
        # The scenario file's folder (for a 3D model's mesh paths), or None.
        self._base_dir_provider = base_dir_provider
        # The spacecraft's 3D model (edited in ModelEditorDialog) and its full
        # inertia: the form shows only the moments, and the products (from a
        # file or the model) must survive a re-edit.
        self._model = copy.deepcopy(config.model) if config is not None else None
        # A fresh spacecraft starts with the stock 3D model, applied (decision MDL-3): its mass properties
        # and facets fill the form below.
        self._fresh = None
        if config is None:
            from ..model3d.satellites import default_spacecraft_values

            self._fresh = default_spacecraft_values(orbit_only=simulation_mode == "orbit_only")
            self._model = self._fresh["model"]
        # The budgets section (equipment list, system modes): no form edits it
        # here, so a re-edit keeps it as it was.
        self._budgets = copy.deepcopy(config.budgets) if config is not None else None
        # The sections with a page of their own (Scenario › Ground link, NASA cFS), kept as they are.
        self._other_pages = {name: copy.deepcopy(getattr(config, name, None)) for name in ("ground_link", "cfs")}
        # The flight software chain and the pointing modes: the controller is chosen here (controller_group), the rest
        # is edited in Software › Modules and modes (slice SW-22).
        self._flight_software = copy.deepcopy(config.flight_software) if config is not None else None
        self._full_inertia = list(config.inertia_kg_m2) if config is not None else list(
            self._fresh["inertia_kg_m2"])
        self._other_spacecraft_names = other_spacecraft_names or []
        # Used only to populate comms_pointing_group's target_ground_station
        # combo below -- same "provider-fed, not cross-checked here"
        # convention as _other_spacecraft_names/pk_chief_combo.
        self._ground_station_names = ground_station_names or []
        # See Scenario.simulation_mode's docstring: "orbit_only" hides the
        # Sensors and actuators and Attitude sections and the Power budget
        # group below (RF link/station-keeping/constant-thrust stay -- none
        # need attitude). Only affects what's SHOWN here; the actual enforcement
        # is schema-level (Scenario.validate()), so a scenario file that
        # already has these set still round-trips correctly if the mode is
        # later switched back to "full_attitude".
        self._orbit_only = simulation_mode == "orbit_only"

        outer_layout = QVBoxLayout(self)
        if embedded:  # a page of the Scenario tree: each section insets its content inside its scroll area (UI-16)
            outer_layout.setContentsMargins(0, 0, 0, 0)
        # What is wrong, when the dialog is opened at a problem or OK finds one (U-12).
        self.problem_banner = ProblemBanner()
        if not embedded:
            outer_layout.addWidget(self.problem_banner)
        self.other_titles = None  # code -> title for the scenario's other fields (the Scenario Editor's)
        self._problem_field = None
        tabs = TabWidget()
        self.tabs = tabs
        outer_layout.addWidget(tabs)
        if embedded:  # a page's form: the banner at its foot, so showing it never moves the field typed in (VC-06)
            outer_layout.addWidget(self.problem_banner)

        # The sections, a page each, in their tab order. A page's form (the
        # Scenario Editor's) builds them a section at a time: Orbit now, the
        # others one per event-loop turn after it, or as soon as a
        # section is shown or one of its fields is read (__getattr__). The
        # whole form at once took 0.35-0.45 s (K-23).
        self._init_config = config
        self._init_providers = (epoch_provider, central_body_provider, epoch_setter)
        self._section_pages = {title: _tab_page(tabs, title) for title in TAB_TITLES}
        self._orbit_only_done: set = set()
        self._finish_each_section = embedded
        self._building_section = False
        self._only_built = False  # tab_of_field() is looking: a missing field builds nothing
        # The order the sections are built in, which is not their tab order: each may use the ones before
        # (Attitude's gains read the inertia of Mass and drag, its wheel biases the actuators; Communications'
        # comms pointing refreshes Attitude's hint). Showing a section builds the ones before it too.
        self._pending_sections = [
            ("Orbit", self._build_orbit_section), ("Mass and drag", self._build_mass_section),
            ("Sensors and actuators", self._build_sensors_section), ("Attitude", self._build_attitude_section),
            ("Navigation", self._build_navigation_section), ("Power", self._build_power_section),
            ("Communications", self._build_comms_section),
            ("Orbit control and propulsion", self._build_propulsion_section),
            ("3D model", self._build_model_tab), (THERMAL_TAB, self._build_thermal_section)]
        self._sensors_tab_index = TAB_TITLES.index("Sensors and actuators")
        self._fsw_tab_index = TAB_TITLES.index("Attitude")
        if self._orbit_only:
            tabs.setTabVisible(self._sensors_tab_index, False)
            tabs.setTabVisible(self._fsw_tab_index, False)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        outer_layout.addWidget(buttons)

        # Real bug, found from a user screenshot: with no explicit size,
        # this dialog opened absurdly small -- even its own first tab's
        # Name/Dry mass rows were clipped behind scrollbars. Unlike
        # propagation_setup_dialog.py's similar (much milder) case,
        # resizing to self.sizeHint() alone would NOT fix this here:
        # every tab is wrapped in its own QScrollArea (see _scrollable()'s
        # own docstring for why), and a QScrollArea's sizeHint() is a
        # small, mostly-arbitrary default -- NOT the wrapped content's
        # real size -- so QDialog's own sizeHint() stays tiny regardless
        # of how much is actually in each tab (confirmed directly: this
        # dialog's sizeHint() measured 530x416 while its own "Orbit /
        # mass" tab content alone needed 572x789, and the widest tab
        # ("Power / propulsion / link budget", before W0-1) needed 715).
        #
        # Picks a width wide enough for every tab's content (so nothing
        # wraps/clips horizontally) and a fixed, generous height -- NOT
        # tall enough to fit the busiest tab without scrolling (that tab
        # alone wants ~1485px, far taller than most screens) -- each
        # tab's own QScrollArea is deliberately there so a busy tab
        # scrolls independently rather than forcing every other tab's
        # dialog that tall (see _scrollable()'s own docstring).
        self._tag_fields()  # the widgets built before the sections
        if embedded:  # a page's form takes the page's size: measuring every tab took 90 ms (M9)
            self.build_sections("Orbit")
            connect_while_alive(tabs.currentChanged, self._on_section_shown)  # sent when a page is deleted (K-44)
            QTimer.singleShot(0, self, self._build_next_section)
            return
        self.build_sections()
        widest_tab_content = max(tabs.widget(i).widget().sizeHint().width() for i in range(tabs.count()))
        # Also wide enough for the tab bar itself -- sized from content
        # alone, the last tab was clipped to a sliver.
        # ensurePolished() first: the theme's bold tab font only applies
        # once the stylesheet polishes the bar, and the unpolished
        # sizeHint() comes out ~100 px short, still scrolling the bar.
        tabs.tabBar().ensurePolished()
        tab_bar_width = tabs.tabBar().sizeHint().width()
        finish_form(self)  # units in the fields, optional groups collapse (M4a)
        # A rate converted from rad/s shows every digit with its unit
        # ("0.057295779513082325°/s"): the three fields go under their label,
        # each as wide as a single number, so the value is not cut (visual
        # sweep VS-03).
        self._attitude_form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows)
        for box in (self.omega1, self.omega2, self.omega3):
            box.setMaximumWidth(NUMBER_FIELD_MAX_WIDTH_PX)
        width = max(650, widest_tab_content + 40, tab_bar_width + 40)
        # Ten sections make a wide tab bar (W0-1): never wider than the screen, where the bar scrolls instead.
        screen = self.screen()
        if screen is not None:
            width = min(width, int(screen.availableGeometry().width() * 0.9))
        self.resize(width, 700)

    def _build_orbit_section(self, orbit_tab: QWidget) -> None:
        """The Orbit section, on ``orbit_tab``: the spacecraft's name and
        its orbit's initial condition."""
        config = self._init_config
        epoch_provider, central_body_provider, epoch_setter = self._init_providers
        layout = QVBoxLayout(orbit_tab)

        top_form = QFormLayout()
        self.name_edit = QLineEdit(config.name if config else "sat-1")
        self.name_edit.textChanged.connect(self._on_name_changed)
        top_form.addRow("Name", self.name_edit)
        layout.addLayout(top_form)
        # "From preset X: n of m values as it gave them" (Phase 5b); hidden for a spacecraft not made from one.
        self.preset_label = set_role(QLabel(), tone="secondary")
        self.preset_label.setWordWrap(True)
        self.preset_label.setVisible(False)
        layout.addWidget(self.preset_label)

        orbit_group = QGroupBox("Orbit initial condition")
        orbit_layout = QVBoxLayout(orbit_group)
        self.orbit_widget = OrbitIcWidget()
        if epoch_provider is not None:
            self.orbit_widget.set_epoch_provider(epoch_provider)
        if central_body_provider is not None:
            self.orbit_widget.set_central_body_provider(central_body_provider)
        if epoch_setter is not None:
            self.orbit_widget.set_epoch_setter(epoch_setter)
        self.orbit_widget.orbit_imported.connect(self._on_orbit_imported)
        orbit_layout.addWidget(self.orbit_widget)
        layout.addWidget(orbit_group)
        self.orbit_widget.value_computed.connect(
            lambda field, value, source: self.value_computed.emit(f"orbit.{field}", value, source))
        self.orbit_widget.reason_requested.connect(lambda field: self.reason_requested.emit(f"orbit.{field}"))

        if config is not None:
            self.orbit_widget.from_dataclass(config.orbit)
        layout.addStretch(1)

    def _build_mass_section(self, mass_tab: QWidget) -> None:
        """The Mass and drag section: mass, centre of mass, inertia, drag
        and solar radiation pressure, and the surface facets."""
        config = self._init_config
        layout = QVBoxLayout(mass_tab)
        mass_form = QFormLayout()
        self.dry_mass_kg = _spin(0.001, 1.0e6, decimals=3, step=10.0, value=config.dry_mass_kg if config else self._fresh["dry_mass_kg"])
        self.dry_mass_kg.setToolTip(
            "Spacecraft mass WITHOUT propellant (the thrusters' propellant, in Orbit control and propulsion, is "
            "tracked separately). Affects acceleration from any force (thrust, drag, SRP) – a heavier "
            "spacecraft responds less to the same force."
        )
        mass_form.addRow("Dry mass [kg]", self.dry_mass_kg)
        layout.addLayout(mass_form)

        inertia_group = QGroupBox("Center of mass and moments of inertia [kg*m^2] (about the center of mass)")
        inertia_group.setToolTip(
            "How the spacecraft's mass is distributed around its own body axes – resistance to "
            "being rotated about each axis, the rotational analog of mass. A larger value on an "
            "axis means a slower response (and a larger commanded torque needed) for a given "
            "attitude maneuver about that axis. Assumed diagonal (a 'principal axis' body frame, "
            "no cross-coupling terms) – the common simplifying assumption for a simple-shaped bus."
        )
        inertia_form = QFormLayout(inertia_group)
        com0 = config.center_of_mass_b_m if config else self._fresh["center_of_mass_b_m"]
        self.com_x, self.com_y, self.com_z = (_spin(-100.0, 100.0, decimals=4, step=0.01, value=v) for v in com0)
        for box in (self.com_x, self.com_y, self.com_z):
            box.setToolTip("Where the center of mass is, from body point B [m]. Facets, thrusters and sensors are "
                           "placed from B, so an offset gives drag, solar pressure and thrust a torque. An "
                           "orbit-only run does not use it.")
        inertia_form.addRow("Center of mass [m] (x, y, z from B)", _hbox(self.com_x, self.com_y, self.com_z))
        inertia0 = config.inertia_kg_m2 if config else self._fresh["inertia_kg_m2"]
        self.ixx = _spin(0.001, 1.0e8, decimals=3, step=1.0, value=inertia0[0])
        self.iyy = _spin(0.001, 1.0e8, decimals=3, step=1.0, value=inertia0[4])
        self.izz = _spin(0.001, 1.0e8, decimals=3, step=1.0, value=inertia0[8])
        inertia_form.addRow("Ixx [kg*m^2]", self.ixx)
        inertia_form.addRow("Iyy [kg*m^2]", self.iyy)
        inertia_form.addRow("Izz [kg*m^2]", self.izz)
        self._new_products_label()
        inertia_form.addRow(self.products_label)
        self._show_products()
        self.gravity_gradient_check = QCheckBox("Enable gravity gradient torque")
        self.gravity_gradient_check.setToolTip(
            "Real torque from the central body's gravity acting across this spacecraft's own inertia "
            "(Basilisk's GravityGradientEffector). Usually negligible next to an active attitude "
            "controller's own torques, but real for a coasting (fsw_mode = None) or high-inertia spacecraft."
        )
        self.gravity_gradient_check.setChecked(config.enable_gravity_gradient if config else False)
        inertia_form.addRow(self.gravity_gradient_check)
        layout.addWidget(inertia_group)

        # Drag/SRP finally get a real editor here (Phase 5) -- previously
        # round-tripped only (see this module's docstring history): no UI
        # existed anywhere to actually SET them, even though engine.service
        # has wired them into the physics since Phase 4. Needed in
        # particular for Scenario.simulation_mode's "orbit_only" cannonball
        # use case, where drag_area_m2/srp_area_m2 ARE the spacecraft's
        # only physical shape.
        drag_srp_group = QGroupBox("Atmospheric drag / solar radiation pressure")
        drag_srp_form = QFormLayout(drag_srp_group)
        self.enable_drag_check = QCheckBox("Enable atmospheric drag")
        self.enable_drag_check.setToolTip(
            "Adds real air-drag deceleration (Basilisk's exponential or NRLMSISE-00 atmosphere "
            "model, set in Propagation setup) – the dominant force shrinking a LEO orbit over "
            "time. Negligible above ~800-1000 km; matters a lot below ~500 km. Turning this on "
            "with no station-keeping configured means the orbit will genuinely decay over the run."
        )
        self.enable_drag_check.setChecked(config.enable_drag if config else False)
        drag_srp_form.addRow(self.enable_drag_check)
        self.drag_coeff = _spin(0.1, 10.0, decimals=3, step=0.1,
                                 value=config.drag_coeff if config else SpacecraftConfig.drag_coeff)
        self.drag_coeff.setToolTip(
            "Dimensionless drag coefficient (Cd) – how efficiently the spacecraft's shape "
            "converts the local atmosphere into drag force. ~2.0-2.2 is a common default for a "
            "generic convex bus; a real value needs a shape-specific aerodynamic analysis."
        )
        drag_srp_form.addRow("Drag coefficient [-]", self.drag_coeff)
        self.drag_area_m2 = _spin(0.0001, 1.0e6, decimals=4, step=0.1,
                                   value=config.drag_area_m2 if config else SpacecraftConfig.drag_area_m2)
        self.drag_area_m2.setToolTip(
            "Cross-sectional area facing the oncoming atmosphere – a flat-plate approximation, "
            "not the spacecraft's full surface area. Bigger = more drag force = faster orbit decay."
        )
        drag_srp_form.addRow("Drag cross-section area [m^2]", self.drag_area_m2)
        self.enable_srp_check = QCheckBox("Enable solar radiation pressure")
        self.enable_srp_check.setToolTip(
            "Adds the real, small push from sunlight photons reflecting/absorbing off the "
            "spacecraft (Basilisk's radiationPressure model) – automatically zero while the "
            "spacecraft is in Earth's shadow. Usually a minor effect next to drag in LEO, but "
            "the dominant long-term perturbation at GEO and beyond, where drag is negligible."
        )
        self.enable_srp_check.setChecked(config.enable_srp if config else False)
        drag_srp_form.addRow(self.enable_srp_check)
        self.srp_coeff = _spin(0.0, 3.0, decimals=3, step=0.1,
                                value=config.srp_coeff if config else SpacecraftConfig.srp_coeff)
        self.srp_coeff.setToolTip(
            "Reflectivity coefficient (Cr): 1.0 = a perfectly absorbing (black) surface, 2.0 = "
            "a perfectly reflecting (mirror) surface – a reflecting surface feels roughly twice "
            "the force for the same cross-section, since the photon's momentum reverses instead "
            "of just stopping."
        )
        drag_srp_form.addRow("SRP reflectivity coefficient [-]", self.srp_coeff)
        self.srp_area_m2 = _spin(0.0001, 1.0e6, decimals=4, step=0.1,
                                  value=config.srp_area_m2 if config else SpacecraftConfig.srp_area_m2)
        self.srp_area_m2.setToolTip(
            "Cross-sectional area facing the Sun – a flat-plate approximation, same idea as the "
            "drag area above but for sunlight pressure instead of atmosphere."
        )
        drag_srp_form.addRow("SRP cross-section area [m^2]", self.srp_area_m2)
        self.earth_radiation_pressure_check = QCheckBox("Add the Earth's albedo and infrared pressure")
        self.earth_radiation_pressure_check.setToolTip(
            "Adds the push of the sunlight that the Earth reflects and of the infrared it emits, on the same "
            "area and coefficient (or facets) as the solar pressure (Basilisk's Earth radiation model). About a "
            "third of the solar pressure in a low orbit. Needs solar radiation pressure and the Earth as the "
            "central body.")
        self.earth_radiation_pressure_check.setChecked(bool(config.earth_radiation_pressure) if config else False)
        drag_srp_form.addRow(self.earth_radiation_pressure_check)
        layout.addWidget(drag_srp_group)

        facet_group = self.facet_group = QGroupBox("Surface facets (attitude-dependent drag / SRP)")
        facet_group.setToolTip("When facets are listed, enabled drag and SRP use them instead of the areas "
                               "above. Needs full-attitude mode.")
        facet_layout = QVBoxLayout(facet_group)
        facet_hint = QLabel("Optional: drag and SRP then use these plates, follow the attitude and add torque.")
        facet_hint.setWordWrap(True)
        facet_layout.addWidget(facet_hint)
        self._new_facet_table()
        facet_layout.addWidget(self.facet_table)
        self.facet_shadowing_check = QCheckBox("Shadow the facets with the 3D model")
        self.facet_shadowing_check.setToolTip(
            "Each facet pushes only with the part of it that the model's other parts leave open to the Sun or "
            "to the flow. Needs a 3D model and facets taken from it.")
        self.facet_shadowing_check.setChecked(bool(config.facet_shadowing) if config else False)
        facet_layout.addWidget(self.facet_shadowing_check)
        layout.addWidget(facet_group)

        arms_group = self.arms_group = QGroupBox("Arms and booms")
        arms_group.setToolTip("Segments that turn or slide during the run: their mass moves and acts on the body. "
                              "Needs full-attitude mode and an rkf45/rkf78 integrator.")
        arms_layout = QVBoxLayout(arms_group)
        arms_hint = QLabel("Optional: each move of a segment turns and shifts the body. See the model page Arms and "
                           "booms.")
        arms_hint.setWordWrap(True)
        arms_layout.addWidget(arms_hint)
        self._new_segment_tables()
        arms_layout.addWidget(QLabel("Hinged segments"))
        arms_layout.addWidget(self.hinged_segment_table)
        arms_layout.addWidget(QLabel("Sliding segments"))
        arms_layout.addWidget(self.sliding_segment_table)
        layout.addWidget(arms_group)
        layout.addStretch(1)

    # The parts of the sections that only this app's own widgets show: in the forms below, and in the C++ pages
    # (gui.spacecraft_native_pages).

    def _new_products_label(self) -> None:
        self.products_label = ValueSheet("Products of inertia", note="Kept from the file or the 3D model.")

    def _new_facet_table(self) -> None:
        self.facet_table = FacetTableWidget()
        self.facet_table.from_list(self._init_config.facets if self._init_config else self._fresh.get("facets", []))

    def _new_solar_array_table(self) -> None:
        self.solar_array_table = SolarArrayTableWidget()
        self.solar_array_table.from_list(self._init_config.solar_arrays if self._init_config else [])

    def _new_slosh_table(self) -> None:
        self.slosh_table = SloshTableWidget()
        self.slosh_table.from_list(self._init_config.slosh if self._init_config else [])

    def _new_segment_tables(self) -> None:
        self.hinged_segment_table = HingedSegmentTableWidget()
        self.sliding_segment_table = SlidingSegmentTableWidget()
        self.hinged_segment_table.from_list(self._init_config.hinged_segments if self._init_config else [])
        self.sliding_segment_table.from_list(self._init_config.sliding_segments if self._init_config else [])

    def _new_power_needs_attitude(self) -> None:
        # Orbit only simulates no attitude, so no Sun angle on the panel: the power system and the flexible
        # arrays are off and hidden there (_ORBIT_ONLY_GROUPS), and the section says why, as Thermal model does.
        self.power_needs_attitude = EmptyState(
            "Power needs the attitude",
            "The power system is simulated on the panel's angle to the Sun, which Orbit only does not simulate. "
            "Switch the scenario's simulation mode to Full attitude to add a power system or solar arrays.",
            action=SWITCH_TO_ATTITUDE if self._embedded else None, compact=True)
        self.power_needs_attitude.button.setToolTip(
            "Set Scenario › General › Simulation mode to Full attitude (Undo brings Orbit only back).")
        self.power_needs_attitude.button.clicked.connect(self.attitude_mode_requested)

    def _new_gain_table(self, rf_link0) -> None:
        self.rf_gain_table = GainTableWidget()
        self.rf_gain_table.from_list(rf_link0.antenna_gain_table if rf_link0 and rf_link0.antenna_gain_table
                                     else [[0.0, 6.0], [30.0, 5.0], [60.0, 2.0], [90.0, -5.0], [180.0, -20.0]])

    def _new_instruments(self, data_handling0) -> None:
        self.dh_instruments = InstrumentTableWidget()
        self.dh_instruments.from_list(data_handling0.instruments if data_handling0
                                      else [InstrumentConfig("housekeeping", 4.0e3)])

    def _new_target_separations(self, pk0) -> None:
        # One row per stage instead of a comma-separated list.
        self.pk_target_separations = NumberListEditor(
            unit="km", minimum=0.0, maximum=1.0e6, decimals=1, growable=True, row_label="Stage",
            default_value=100.0,  # [km]
        )
        self.pk_target_separations.set_values(list(pk0.target_separation_km) if pk0 else [100.0])
        self.pk_target_separations.setToolTip(
            "Along-track distance to hold ahead of the chief. With several stages, the target "
            "moves to the next one every 'Reconfiguration interval' and holds the last one."
        )

    def _new_roe_targets(self, roe0) -> None:
        self.roe_targets = RoeTargetTableWidget()
        default_target = RoeTargetConfig(0.0, [0.0, -2000.0, 0.0, 0.0, 0.0, 0.0])  # [day], [m] 2 km behind
        self.roe_targets.from_list(roe0.targets if roe0 else [default_target])

    def _new_budget_group(self) -> None:
        """The delta-V and propellant budget's inputs (ESA AD10)."""
        from .budget_widget import BudgetInputsGroup

        self.budget_group = BudgetInputsGroup(self._init_config.propellant_budget if self._init_config else None)

    def _build_sensors_section(self, sensors_tab: QWidget) -> None:
        """The Sensors and actuators section."""
        config = self._init_config
        sensors_layout = QVBoxLayout(sensors_tab)
        sensors_layout.addWidget(set_role(QLabel("Sensors"), role="heading"))
        self.sensor_list = SensorActuatorListWidget(SensorConfig, SUPPORTED_SENSOR_KINDS)
        sensors_layout.addWidget(self.sensor_list)
        sensors_layout.addWidget(set_role(QLabel("Actuators"), role="heading"))
        self.actuator_list = SensorActuatorListWidget(ActuatorConfig, SUPPORTED_ACTUATOR_KINDS)
        sensors_layout.addWidget(self.actuator_list)
        sensors_layout.addStretch(1)  # the lists at their height, each near its heading
        if config is not None:
            self.sensor_list.from_list(config.sensors)
            self.actuator_list.from_list(config.actuators)

    def _build_attitude_section(self, fsw_tab: QWidget) -> None:
        """The Attitude section: the flight software's mode, pointing,
        timeline and gains, the initial attitude and rate, and the
        momentum management."""
        config = self._init_config
        layout = QVBoxLayout(fsw_tab)
        fsw_form = QFormLayout()
        self.fsw_mode_combo = ComboBox()
        self.fsw_mode_combo.setToolTip(
            "Which attitude-control GUIDANCE law this spacecraft runs – what direction it "
            "tries to point, computed fresh every tick from the real simulated state (never a "
            "fixed, pre-scripted attitude). 'None' means no active control: the spacecraft "
            "coasts under whatever torques are actually turned on (e.g. gravity gradient) with "
            "no corrective response. The hint text below updates with what the selected mode "
            "needs in 'FSW params' underneath."
        )
        self.fsw_mode_combo.addItem(_FSW_MODE_NONE_LABEL, userData=None)
        for mode in pointing_modes.MODE_ORDER:  # its label shown, its code kept (UI-08)
            self.fsw_mode_combo.addItem(mode_label(mode), userData=mode)
            self.fsw_mode_combo.setItemData(self.fsw_mode_combo.count() - 1, f"fsw_mode: {mode}",
                                            Qt.ItemDataRole.ToolTipRole)
        if config is not None and config.fsw_mode is not None:
            index = self.fsw_mode_combo.findData(config.fsw_mode)
            if index >= 0:
                self.fsw_mode_combo.setCurrentIndex(index)
        self.fsw_mode_combo.currentIndexChanged.connect(self._on_fsw_mode_changed)
        fsw_form.addRow("FSW mode", self.fsw_mode_combo)
        layout.addLayout(fsw_form)

        self.fsw_hint_label = QLabel(pointing_modes.hint_text(self.fsw_mode_combo.currentData()))
        self.fsw_hint_label.setWordWrap(True)
        set_role(self.fsw_hint_label, tone="secondary")
        fsw_form.addRow("", self.fsw_hint_label)

        self._new_fsw_params_group()
        layout.addWidget(self.fsw_params_group)
        self._new_timeline_editor()
        layout.addWidget(self.timeline_editor)

        self._new_control_groups()
        layout.addWidget(self.controller_group)
        layout.addWidget(self.control_design_group)
        layout.addWidget(self.control_group)
        self._show_control_groups()  # once they are in the page: a group without a parent shows as a window

        attitude_group = QGroupBox("Initial attitude / body rate")
        attitude_group.setToolTip(
            "The spacecraft's starting orientation and spin rate at the epoch – only matters "
            "if 'Full attitude' mode is selected (rotational dynamics aren't simulated in "
            "'Orbit only' mode, so these fields are ignored there)."
        )
        attitude_form = QFormLayout(attitude_group)
        self._attitude_form = attitude_form
        sigma0 = config.sigma_bn_init if config else [0.0, 0.0, 0.0]
        omega0 = config.omega_bn_b_init_rad_s if config else [0.0, 0.0, 0.0]
        self.sigma1 = _spin(-1.0, 1.0, decimals=6, step=0.01, value=sigma0[0])
        self.sigma2 = _spin(-1.0, 1.0, decimals=6, step=0.01, value=sigma0[1])
        self.sigma3 = _spin(-1.0, 1.0, decimals=6, step=0.01, value=sigma0[2])
        # In deg/s, as every rate of the app; the file keeps omega_bn_b_init_rad_s (audit 2026-12 HF-14).
        self.omega1, self.omega2, self.omega3 = (_spin(-600.0, 600.0, decimals=4, step=0.1) for _axis in range(3))
        for box, value in zip((self.omega1, self.omega2, self.omega3), omega0):
            set_file_value(box, value, RAD_TO_DEG)
        _sigma_tip = (
            "Starting attitude, as a Modified Rodrigues Parameter (MRP) set – Basilisk's own "
            "compact 3-number attitude representation (no gimbal lock, unlike Euler angles; no "
            "redundant 4th component, unlike quaternions). All zeros means the body frame starts "
            "exactly aligned with the inertial frame. A magnitude close to 1 means close to a "
            "180° rotation; MRPs switch to an equivalent 'shadow set' past that to stay "
            "numerically well-behaved, which is why the range here is capped at +/-1.\n"
            "Basilisk: sigma_BN (sigma_bn_init in the scenario file)."
        )
        for box in (self.sigma1, self.sigma2, self.sigma3):
            box.setToolTip(_sigma_tip)
        _omega_tip = (
            "Starting angular velocity about each BODY axis (not inertial) – how fast the "
            "spacecraft is tumbling/spinning at the epoch. All zeros means it starts perfectly "
            "at rest relative to inertial space. A nonzero value here is exactly how a "
            "'detumble' scenario is set up: start fast, watch the chosen FSW mode slow it down.\n"
            "Shown in °/s, saved in the scenario in rad/s (omega_bn_b_init_rad_s); Basilisk's omega_BN_B."
        )
        for box in (self.omega1, self.omega2, self.omega3):
            box.setToolTip(_omega_tip)
        # Words in the labels, Basilisk's names in the tooltips (audit 2026-12 HF-14).
        attitude_form.addRow("Initial attitude [-] (MRP, body B relative to EME2000 N)",
                              _hbox(self.sigma1, self.sigma2, self.sigma3))
        attitude_form.addRow("Initial body rate [deg/s] (body frame B)",
                              _hbox(self.omega1, self.omega2, self.omega3))
        layout.addWidget(attitude_group)

        # Requires BOTH a "reaction_wheel" AND a "thruster" actuator on this
        # spacecraft (see schema.scenario.MomentumDumpingConfig's docstring
        # for why mixing those two kinds is otherwise rejected) -- not
        # cross-checked here against the Sensors and actuators section's current
        # contents, same as every other config on this tab (e.g. phasing
        # -keeping's chief dropdown): SpacecraftConfig.validate() is the
        # single source of truth, surfaced to the user via this dialog's
        # live validity indicator rather than duplicated here.
        md0 = config.momentum_dumping if config else None
        self.momentum_dumping_group = QGroupBox("Momentum dumping (RW desaturation via thrusters)")
        self.momentum_dumping_group.setCheckable(True)
        self.momentum_dumping_group.setToolTip(
            "Checking this ON fires thrusters in short pulses to bleed off reaction-wheel "
            "momentum whenever it builds up too far – wheels alone can't shed momentum they've "
            "absorbed from persistent external torques (e.g. gravity gradient), so without this "
            "they'd eventually saturate and lose control authority. Thrusters here are used ONLY "
            "for desaturation, never for primary pointing (that stays on the reaction wheels). "
            "REQUIRES both 'reaction_wheel' and 'thruster' actuators configured on this "
            "spacecraft's Sensors and actuators section."
        )
        self.momentum_dumping_group.setChecked(md0 is not None)
        md_form = QFormLayout(self.momentum_dumping_group)
        self.md_hs_max = _spin(1.0e-6, 1.0e6, decimals=3, step=1.0, value=md0.hs_max if md0 else 50.0)
        self.md_hs_max.setToolTip(
            "Total reaction-wheel angular momentum magnitude that triggers a desaturation "
            "burn. Set this somewhat BELOW the sum of the wheels' own momentum capacities "
            "(their maxMomentum params in the Sensors and actuators section), so desaturation fires "
            "before any wheel actually saturates, not after."
        )
        md_form.addRow("Momentum threshold [N*m*s]", self.md_hs_max)
        self.md_thr_min_fire_time = _spin(1.0e-4, 100.0, decimals=4, step=0.01,
                                           value=md0.thr_min_fire_time if md0 else 0.02)
        self.md_thr_min_fire_time.setToolTip(
            "Shortest thruster pulse this controller will command – a real thruster valve "
            "can't open for an arbitrarily short time, so a commanded pulse shorter than this "
            "gets rounded up (or skipped)."
        )
        md_form.addRow("Thruster firing resolution [s]", self.md_thr_min_fire_time)
        self.md_max_counter_value = _spin(1, 100000, decimals=0, step=10,
                                           value=md0.max_counter_value if md0 else 100)
        self.md_max_counter_value.setToolTip(
            "Minimum number of attitude-control cycles to wait between desaturation firings, "
            "even if the momentum threshold is already crossed – avoids firing thrusters so "
            "often that they fight the reaction wheels' own control authority."
        )
        md_form.addRow("Control periods between firings [-]", self.md_max_counter_value)
        layout.addWidget(self.momentum_dumping_group)

        # The alternative desaturation strategy to momentum_dumping above --
        # requires "reaction_wheel" AND "magnetic_torque_rod" actuators
        # instead of "thruster" (see MagneticMomentumManagementConfig's
        # docstring for why the two strategies are mutually exclusive).
        # wheel_speed_biases_rad_s is one labelled box per reaction_wheel
        # actuator (gui.number_list.NumberListEditor), rebuilt whenever the
        # actuator list changes.
        mmm0 = config.magnetic_momentum_management if config else None
        self.magnetic_momentum_management_group = QGroupBox(
            "Magnetic momentum management (RW desaturation via torque rods)"
        )
        self.magnetic_momentum_management_group.setCheckable(True)
        self.magnetic_momentum_management_group.setToolTip(
            "Checking this ON continuously (not in discrete bursts, unlike 'Momentum dumping' "
            "above) biases the reaction wheels' commanded motor torque to drive each wheel's "
            "speed toward a target bias, using whatever magnetic torque the central body's magnetic "
            "field allows at the spacecraft's current position. The alternative "
            "desaturation strategy to 'Momentum dumping' – use ONE or the other, never both. "
            "REQUIRES both 'reaction_wheel' and 'magnetic_torque_rod' actuators on this "
            "spacecraft, and Earth, Mercury or Jupiter as the central body."
        )
        self.magnetic_momentum_management_group.setChecked(mmm0 is not None)
        mmm_form = QFormLayout(self.magnetic_momentum_management_group)
        self._new_wheel_speed_biases(mmm0)
        mmm_form.addRow("Wheel speed biases", self.mmm_wheel_speed_biases)
        self.mmm_c_gain = _spin(1.0e-9, 1.0e6, decimals=6, step=0.001, value=mmm0.c_gain if mmm0 else 0.003)
        self.mmm_c_gain.setToolTip(
            "Control gain mapping each wheel's speed error (from its bias above) to a desired "
            "magnetic torque: the torque is -cGain times the wheels' momentum error (Basilisk's "
            "mtbMomentumManagement), so the gain is in 1/s. Higher = more aggressively pulls wheel "
            "speed toward the bias, at the cost of a more aggressive torque-rod command."
        )
        mmm_form.addRow("Control gain [1/s]", self.mmm_c_gain)
        layout.addWidget(self.magnetic_momentum_management_group)

        # B-dot detumble with the torque rods, then the attitude control (I42-32, decisions BD-1 to BD-8).
        det0 = config.detumble if config else None
        self.detumble_group = QGroupBox("Detumble (B-dot with the torque rods)")
        self.detumble_group.setCheckable(True)
        self.detumble_group.setToolTip(
            "From the start of the run the torque rods take out the body rate (B-dot law) while the reaction "
            "wheels rest. When the rate stays below the limit for the hold time, the wheels and the pointing "
            "mode take over. Needs 'magnetic_torque_rod' and 'reaction_wheel' actuators and Earth, Mercury or "
            "Jupiter as the central body."
        )
        self.detumble_group.setChecked(det0 is not None)
        det_form = QFormLayout(self.detumble_group)
        self.det_until_rate_deg_s = precise_spin(1.0e-4, 1.0e3, det0.until_rate_deg_s if det0 else 0.5,
                                           decimals=3, step=0.1, suffix="deg/s")
        self.det_until_rate_deg_s.setToolTip("The body rate below which the detumble ends.")
        det_form.addRow("End below rate", self.det_until_rate_deg_s)
        self.det_hold_s = precise_spin(0.0, 1.0e6, det0.hold_s if det0 else 60.0, decimals=1, step=10.0, suffix="s")
        self.det_hold_s.setToolTip("How long the rate must stay below the limit before the wheels take over.")
        det_form.addRow("Hold time", self.det_hold_s)
        self.det_gain_n_m_s = precise_spin(0.0, 1.0e6, det0.gain_n_m_s if det0 and det0.gain_n_m_s is not None else 0.0,
                                     decimals=6, step=0.001, suffix="N*m*s")
        self.det_gain_n_m_s.setSpecialValueText("Published gain")
        self.det_gain_n_m_s.setToolTip(
            "The B-dot gain k of m = -(k / |B|²) dB/dt. At its lowest, the run takes the published gain "
            "2 n (1 + sin i) J_min (Avanzini and Giulietti, 2012) from the orbit and the inertia."
        )
        det_form.addRow("Gain", self.det_gain_n_m_s)
        layout.addWidget(self.detumble_group)
        self._refresh_fsw_hint()
        layout.addStretch(1)

    def _new_fsw_params_group(self) -> None:
        """The parameters of the guidance mode chosen in ``fsw_mode_combo``."""
        config = self._init_config
        # Guidance parameters for the selected mode: one labelled row each
        # (real user feedback: the old bullet list over a raw JSON box was
        # "bad UI/UX").
        self.fsw_params_group = QGroupBox("Pointing parameters")
        fsw_params_layout = QVBoxLayout(self.fsw_params_group)
        fsw_params_header = QHBoxLayout()
        self.fsw_params_legend = QLabel("Unticked parameters use the default. Hover a name for details.")
        set_role(self.fsw_params_legend, tone="secondary")
        # It wraps: on one line beside the button it held the Attitude page wider than the room left
        # by the Inspector at 1280 x 720, and the page scrolled sideways (Windows fonts, audit 2026-12 VC-01).
        self.fsw_params_legend.setWordWrap(True)
        fsw_params_header.addWidget(self.fsw_params_legend, 1)
        self.fsw_reset_template_button = QPushButton("Reset to template")
        self.fsw_reset_template_button.setToolTip("Put this mode's parameters back to a working example.")
        self.fsw_reset_template_button.clicked.connect(self._on_fsw_reset_template)
        fsw_params_header.addWidget(self.fsw_reset_template_button)
        fsw_params_layout.addLayout(fsw_params_header)
        self.fsw_param_form = ParamForm(path="fsw_params")
        fsw_params_layout.addWidget(self.fsw_param_form)
        self._current_fsw_mode = self.fsw_mode_combo.currentData()
        self._fsw_mode_params: dict = {}
        initial_fsw_params = (dict(config.fsw_params) if config
                              else self._fsw_default_params(self._current_fsw_mode))
        self._build_fsw_form(self._current_fsw_mode, initial_fsw_params)

    def _new_timeline_editor(self) -> None:
        config = self._init_config
        self.timeline_editor = AttitudeTimelineEditor()
        self.timeline_editor.set_ground_station_names(self._ground_station_names)
        self.timeline_editor.set_spacecraft_names(self._other_spacecraft_names)
        self.timeline_editor.set_entries(list(config.attitude_timeline) if config else [])

    def _new_control_groups(self) -> None:
        """The gains of the attitude control, and their design from a bandwidth."""
        config = self._init_config
        self.control_group = QGroupBox("Control gains (MRP feedback)")
        control_layout = QVBoxLayout(self.control_group)
        # The gains applied while K or P is unticked, a value per row (UI audit UI-14).
        self.control_legend = ValueSheet("Applied while unticked")
        reference = control_gains.MRP_GAIN_REFERENCE_INERTIA_KG_M2  # [kg*m^2]
        self.control_legend.setToolTip(
            f"The reference gains (K {control_gains.DEFAULT_MRP_GAINS['K']:g}, P {control_gains.DEFAULT_MRP_GAINS['P']:g}"
            f", tuned for a {reference:g} kg·m² spacecraft) times this spacecraft's mean inertia / {reference:g} kg·m².")
        control_layout.addWidget(self.control_legend)
        self.control_param_form = ParamForm(path="control_params")
        self.control_param_form.set_specs(pointing_modes.GAIN_PARAMS, dict(config.control_params) if config else {})
        control_layout.addWidget(self.control_param_form)
        # What the applied gains give about each body axis (42 review I42-02): the small-angle loop's natural
        # frequency, damping and settling, never K and P alone.
        self.gain_response_table = ValueTable(
            "What the gains give", ["Axis", "Frequency [Hz]", "Damping", "Settling [s]", "Overshoot [%]"],
            numeric=(1, 2, 3, 4),
            note="Small turns about each body axis, settling to 2 % of the first error. Actuator limits and the "
                 "flight software step are left out.")
        self.gain_response_table.note_label.setWordWrap(True)  # the form's width, never wider
        control_layout.addWidget(self.gain_response_table)
        self.gain_response_notes = NoteList("warning")
        control_layout.addWidget(self.gain_response_notes)
        self.control_param_form.changed.connect(self._show_gain_response)
        for box in (self.ixx, self.iyy, self.izz):
            box.valueChanged.connect(self._show_default_gains)
        self._show_default_gains()
        # K and P from a bandwidth and a damping ratio (42 review I42-02 step 2, decision GD-1), above the gains.
        self.control_design_group = GainDesignGroup(config.control_design if config else None,
                                                    self.control_param_form, self._inertia_from_form)
        self.gd_natural_frequency_hz = self.control_design_group.frequency_spin
        self.gd_damping_ratio = self.control_design_group.damping_spin
        self.gd_inertia_axis_combo = self.control_design_group.axis_combo
        for box in (self.ixx, self.iyy, self.izz):
            box.valueChanged.connect(self.control_design_group.inertia_changed)
        self._new_controller_group()

    def _new_controller_group(self) -> None:
        """The choice of the controller (decision CTL-1), above the gains, which show while they control."""
        self.controller_group = ControllerGroup(
            self._flight_software, self._inertia_from_form, lambda: self.control_param_form.params(),
            lambda: self.fsw_step_provider() if self.fsw_step_provider is not None else None)
        self.controller_combo = self.controller_group.combo
        self.controller_group.changed.connect(self._show_control_groups)
        self.fsw_mode_combo.currentIndexChanged.connect(self._show_control_groups)
        for box in (self.ixx, self.iyy, self.izz):
            box.valueChanged.connect(self.controller_group.inertia_changed)

    def _show_control_groups(self, *_args) -> None:
        """The control gains and their design only while they control the
        spacecraft; hidden, they stay in the file."""
        mode = self.fsw_mode_combo.currentData()
        self.controller_group.set_mode(mode)
        shown = mode is None or self.controller_group.uses_control_gains()
        self.control_design_group.setVisible(shown)
        self.control_group.setVisible(shown)

    def _new_wheel_speed_biases(self, mmm0) -> None:
        # One labelled box per reaction wheel (real user feedback: the old
        # comma-separated list had to match the wheels' order by position,
        # with nothing on screen showing which number was which wheel).
        self.mmm_wheel_speed_biases = NumberListEditor(
            unit="rad/s", minimum=-1.0e4, maximum=1.0e4, decimals=1,
            empty_text="Add reaction wheels in the Sensors and actuators section first.",
        )
        self.mmm_wheel_speed_biases.setToolTip(
            "The speed this controller pulls each reaction wheel toward. One row per "
            "'reaction_wheel' actuator in the Sensors and actuators section."
        )
        self._follow_wheels(mmm0)

    def _follow_wheels(self, mmm0) -> None:
        self._mmm_initial_biases = list(mmm0.wheel_speed_biases_rad_s) if mmm0 else []
        self._refresh_wheel_bias_rows()
        self.actuator_list.changed.connect(self._refresh_wheel_bias_rows)

    def _build_navigation_section(self, nav_tab: QWidget) -> None:
        """The Navigation section: the navigation errors the flight
        software sees, and optical and landmark navigation."""
        config = self._init_config
        layout = QVBoxLayout(nav_tab)
        self._build_navigation_error_group(config.navigation_error if config else None)
        layout.addWidget(self.navigation_error_group)
        self._build_optical_navigation_group(config.optical_navigation if config else None, layout)
        self._build_landmark_navigation_group(config.landmark_navigation if config else None, layout)
        layout.addStretch(1)

    def _build_power_section(self, power_tab: QWidget) -> None:
        """The Power section: the simulated power system, the flexible solar
        arrays and the equipment list's summary."""
        config = self._init_config
        # The power system is OFF by default (unchecked group box) -- turning it
        # on is the only input needed beyond the numbers themselves;
        # engine.service does the rest. See PowerConfig's docstring for
        # exactly what it does and doesn't affect.
        layout = QVBoxLayout(power_tab)

        self._new_power_needs_attitude()
        layout.addWidget(self.power_needs_attitude)  # parent it first: shown parentless it would be a window
        self.power_needs_attitude.setVisible(self._orbit_only)

        power0 = config.power if config else None
        self.power_group = QGroupBox("Power budget (solar panel + battery)")
        self.power_group.setCheckable(True)
        self.power_group.setToolTip(
            "Checking this ON simulates a real power system for this spacecraft: a solar panel "
            "whose generation depends on the ACTUAL simulated panel-to-Sun angle and eclipse "
            "state each tick (not an estimate), feeding a battery that other loads (bus power, "
            "and comms power if comms_pointing is configured) draw down. Needed for the "
            "Mission Dashboard's and Results' battery-charge series to mean anything."
        )
        self.power_group.setChecked(power0 is not None)
        power_form = QFormLayout(self.power_group)
        self.panel_area_m2 = _spin(0.001, 1.0e4, decimals=3, step=0.1,
                                    value=power0.panel_area_m2 if power0 else 1.2)
        self.panel_area_m2.setToolTip("Total deployed solar panel area. Bigger = more generated power.")
        self.panel_efficiency = _spin(0.001, 1.0, decimals=4, step=0.01,
                                       value=power0.panel_efficiency if power0 else DEFAULT_PANEL_EFFICIENCY)
        self.panel_efficiency.setToolTip(
            "Fraction of incident sunlight actually converted to electrical power (0-1). "
            "~0.28-0.30 is typical for real triple-junction space-grade solar cells."
        )
        panel_normal0 = power0.panel_normal_b if power0 else [0.0, 0.0, 1.0]
        self.panel_normal_x = _spin(-1.0, 1.0, decimals=4, step=0.1, value=panel_normal0[0])
        self.panel_normal_y = _spin(-1.0, 1.0, decimals=4, step=0.1, value=panel_normal0[1])
        self.panel_normal_z = _spin(-1.0, 1.0, decimals=4, step=0.1, value=panel_normal0[2])
        _panel_normal_tip = (
            "Unit vector (in the spacecraft BODY frame) the panel's flat face points along. "
            "Generated power depends on the real angle between this axis and the actual Sun "
            "direction each tick – straight at the Sun generates the most power, edge-on "
            "generates none. This is also the natural axis for Sun-pointing/Sun-safe FSW modes "
            "to aim at the Sun."
        )
        for box in (self.panel_normal_x, self.panel_normal_y, self.panel_normal_z):
            box.setToolTip(_panel_normal_tip)
        self.bus_idle_power_w = _spin(0.0, 1.0e5, decimals=2, step=1.0,
                                       value=power0.bus_idle_power_w if power0 else PowerConfig.bus_idle_power_w)
        self.bus_idle_power_w.setToolTip(
            "A constant always-on load (avionics/thermal/ADCS housekeeping) that drains the "
            "battery continuously, day and night, regardless of what the panel is generating."
        )
        self.battery_capacity_wh = _spin(0.001, 1.0e6, decimals=2, step=10.0,
                                          value=power0.battery_capacity_wh if power0
                                          else PowerConfig.battery_capacity_wh)
        self.battery_capacity_wh.setToolTip(
            "Total energy the battery can hold. A smaller capacity means the state-of-charge "
            "swings faster and further during each eclipse – watch for it hitting 0% in the "
            "Results if this is set too small for the load."
        )
        self.battery_initial_soc = _spin(0.0, 1.0, decimals=4, step=0.05,
                                          value=power0.battery_initial_soc if power0
                                          else PowerConfig.battery_initial_soc)
        self.battery_initial_soc.setToolTip(
            "Battery charge level at the epoch, as a fraction of capacity above (1.0 = fully "
            "charged, 0.0 = fully depleted). Only affects the starting point – the simulated "
            "charge/discharge cycle afterward is entirely real generation minus real loads."
        )
        power_form.addRow("Panel area [m^2]", self.panel_area_m2)
        power_form.addRow("Panel efficiency [-]", self.panel_efficiency)
        power_form.addRow("Panel normal (body frame, 3 components)",
                           _hbox(self.panel_normal_x, self.panel_normal_y, self.panel_normal_z))
        power_form.addRow("Bus idle power [W]", self.bus_idle_power_w)
        power_form.addRow("Battery capacity [W*hr]", self.battery_capacity_wh)
        power_form.addRow("Battery initial state of charge [-]", self.battery_initial_soc)
        layout.addWidget(self.power_group)

        array_group = self.solar_array_group = QGroupBox("Flexible solar arrays")
        array_group.setToolTip("Deployed arrays that flex: their mass and inertia move on a spring-damper hinge "
                               "and act on the body. Needs full-attitude mode and an rkf45/rkf78 integrator.")
        array_layout = QVBoxLayout(array_group)
        array_hint = QLabel("Optional: slews and torques make them flex, and with a power budget each generates "
                            "power facing its own cell-side normal. See User Manual, chapter 12.")
        array_hint.setWordWrap(True)
        array_layout.addWidget(array_hint)
        self._new_solar_array_table()
        array_layout.addWidget(self.solar_array_table)
        layout.addWidget(array_group)

        slosh_group = self.slosh_group = QGroupBox("Propellant slosh")
        slosh_group.setToolTip("Liquid that moves in a tank: a spring-mass or pendulum mode on the body. Needs "
                               "full-attitude mode and an rkf45/rkf78 integrator.")
        slosh_layout = QVBoxLayout(slosh_group)
        slosh_hint = QLabel("Optional: thrust, slews and spin make the liquid move and push back on the body. "
                            "See the model page Flight software and navigation, Propellant slosh.")
        slosh_hint.setWordWrap(True)
        slosh_layout.addWidget(slosh_hint)
        self._new_slosh_table()
        slosh_layout.addWidget(self.slosh_table)
        layout.addWidget(slosh_group)

        self._build_budgets_summary(layout, config)
        layout.addStretch(1)

    def _build_comms_section(self, comms_tab: QWidget) -> None:
        """The Communications section: the downlink RF link budget, data
        handling and comms pointing."""
        config = self._init_config
        layout = QVBoxLayout(comms_tab)
        rf_link0 = config.rf_link if config else None
        # Where the antenna sits on the 3D model: edited in the 3D model editor's Equipment tab.
        self._rf_antenna_mount = copy.deepcopy(rf_link0.antenna_mount) if rf_link0 is not None else None
        self.rf_link_group = QGroupBox("Downlink RF link budget")
        self.rf_link_group.setCheckable(True)
        self.rf_link_group.setToolTip(
            "Checking this ON computes the downlink Eb/N0 margin (a free-space-path-loss budget, "
            "evaluated against the real simulated slant range to each configured ground station). "
            "A positive margin means the link closes with that much headroom; negative means it "
            "doesn't close at that range with these numbers. With 'Data handling' below ON, the "
            "transmitter sends data only while the margin is at least the required margin: 0 dB, "
            "or the project configuration's link.required_margin_db."
        )
        self.rf_link_group.setChecked(rf_link0 is not None)
        rf_form = QFormLayout(self.rf_link_group)
        self.tx_power_w = _spin(0.001, 1.0e4, decimals=3, step=1.0, value=rf_link0.tx_power_w if rf_link0 else 15.0)
        self.tx_power_w.setToolTip("Downlink transmitter's RF output power. Higher = more margin, longer range.")
        self.frequency_ghz = _spin(0.001, 1.0e3, decimals=6, step=0.1,
                                    value=(rf_link0.frequency_hz / 1.0e9) if rf_link0 else 8.2)
        self.frequency_ghz.setToolTip(
            "Downlink carrier frequency. Higher frequencies suffer more free-space path loss "
            "for the same distance, but typically allow a higher-gain antenna in the same "
            "physical size (common bands: ~2.2 GHz S-band, ~8.2 GHz X-band). Shown in GHz, saved in "
            "the scenario in Hz (rf_link.frequency_hz)."
        )
        self.data_rate_mbps = _spin(1.0e-6, 1.0e6, decimals=6, step=1.0,
                                     value=(rf_link0.data_rate_bps / 1.0e6) if rf_link0 else 1.0)
        self.data_rate_mbps.setToolTip(
            "Downlink data rate. Higher data rate spreads the same received power over more "
            "bits per second, which REDUCES the margin – there's a direct trade between "
            "downlink speed and link robustness. Shown in Mbit/s, saved in the scenario in bit/s "
            "(rf_link.data_rate_bps)."
        )
        self.tx_antenna_gain_dbi = _spin(-50.0, 100.0, decimals=2, step=1.0,
                                          value=rf_link0.tx_antenna_gain_dbi if rf_link0
                                          else RFLinkConfig.tx_antenna_gain_dbi)
        self.tx_antenna_gain_dbi.setToolTip(
            "Spacecraft downlink antenna's gain – how much it concentrates its RF power toward "
            "the ground station rather than radiating it evenly in all directions. 0 dBi is an "
            "idealized unity-gain (omnidirectional) antenna."
        )
        self.rf_implementation_loss_db = _spin(0.0, 50.0, decimals=2, step=0.5,
                                                 value=rf_link0.implementation_loss_db if rf_link0 else 2.0)
        self.rf_implementation_loss_db.setToolTip(
            "A lumped catch-all loss (pointing error, polarization mismatch, hardware "
            "imperfection, etc.) subtracted from the link budget as a fixed penalty – ~2 dB is "
            "a common rough default when these aren't modeled individually."
        )
        self.required_ebno_db = _spin(-50.0, 50.0, decimals=2, step=0.5,
                                       value=rf_link0.required_ebno_db if rf_link0 else 6.0)
        self.required_ebno_db.setToolTip(
            "The minimum Eb/N0 (energy per bit over noise density) the ground receiver's "
            "modulation and coding scheme needs to decode the signal reliably. The reported "
            "margin is the ACTUAL computed Eb/N0 minus this number – a more robust "
            "modulation/coding scheme needs a lower number here and is easier to close."
        )
        # antenna_beamwidth_deg (Optional[float]): None (the checkbox below
        # UNCHECKED) keeps the pre-existing behavior of every scenario that
        # predates this field -- no pointing-loss term at all. Checking it
        # ON adds a real pointing-loss term to the link margin, driven by
        # this spacecraft's own ACTUAL achieved comms_pointing error (see
        # RFLinkConfig.antenna_beamwidth_deg's own docstring for the
        # parabolic-pattern falloff this applies) -- pairs naturally with
        # the 'Comms pointing' group of this section, though nothing here
        # enforces that pairing (same not-cross-checked-here convention).
        self.rf_beamwidth_check = QCheckBox("Model antenna pointing loss")
        self.rf_beamwidth_check.setChecked(rf_link0.antenna_beamwidth_deg is not None if rf_link0 else False)
        self.rf_beamwidth_check.toggled.connect(lambda checked: self.rf_beamwidth_deg.setEnabled(checked))
        rf_form.addRow(self.rf_beamwidth_check)
        self.rf_beamwidth_deg = _spin(
            0.001, 180.0, decimals=3, step=1.0,
            value=(rf_link0.antenna_beamwidth_deg if rf_link0 and rf_link0.antenna_beamwidth_deg else 10.0),
        )
        self.rf_beamwidth_deg.setEnabled(self.rf_beamwidth_check.isChecked())
        self.rf_beamwidth_deg.setToolTip(
            "Half-power beamwidth of this spacecraft's downlink antenna pattern – narrower "
            "(smaller) beamwidths need more precise pointing (via 'Comms pointing' below) "
            "to avoid a real link-margin penalty. Only used while the checkbox above is ON."
        )
        rf_form.addRow("Antenna beamwidth [deg]", self.rf_beamwidth_deg)
        rf_form.addRow("TX power [W]", self.tx_power_w)
        rf_form.addRow("Carrier frequency [GHz]", self.frequency_ghz)
        rf_form.addRow("Data rate [Mbit/s]", self.data_rate_mbps)
        rf_form.addRow("TX antenna gain [dBi]", self.tx_antenna_gain_dbi)
        rf_form.addRow("Implementation/pointing loss [dB]", self.rf_implementation_loss_db)
        rf_form.addRow("Required Eb/N0 [dB]", self.required_ebno_db)

        # Antenna pattern: how the gain falls off away from boresight,
        # evaluated against the real attitude (RFLinkConfig.antenna_pattern).
        self.rf_pattern_combo = ComboBox()
        for label, value in (("Fixed gain", "fixed"), ("Patch antenna (cos^n from the peak gain)", "cosine"),
                             ("Gain table from the datasheet", "table")):
            self.rf_pattern_combo.addItem(label, value)
        self.rf_pattern_combo.setCurrentIndex(
            max(0, self.rf_pattern_combo.findData(rf_link0.antenna_pattern if rf_link0 else "fixed")))
        self.rf_pattern_combo.setToolTip(
            "Fixed gain: the TX antenna gain toward every station. Patch: the gain falls off as "
            "cos^n of the angle off boresight (n from the peak gain), and behind the ground plane "
            "it is the front-to-back ratio below the peak. Table: the gain against angle from "
            "the antenna's datasheet. Patch and table use the simulated attitude."
        )
        rf_form.addRow("Antenna pattern", self.rf_pattern_combo)
        self.rf_front_to_back_db = _spin(0.0, 60.0, decimals=1, step=1.0,
                                         value=rf_link0.antenna_front_to_back_db if rf_link0 else 15.0)
        self.rf_front_to_back_db.setToolTip(
            "Patch only: how far below the peak the gain is behind the ground plane. Take it from "
            "the datasheet; 15 dB is only a starting value."
        )
        rf_form.addRow("Front-to-back ratio [dB]", self.rf_front_to_back_db)
        self._new_gain_table(rf_link0)
        rf_form.addRow("Gain table", self.rf_gain_table)
        boresight0 = rf_link0.antenna_boresight_b if rf_link0 else None
        self.rf_boresight_check = QCheckBox("Antenna boresight (body frame)")
        self.rf_boresight_check.setChecked(boresight0 is not None)
        self.rf_boresight_check.setToolTip(
            "The body axis the antenna points along. Unticked: the comms-pointing boresight is used "
            "if comms pointing is on. Patch and table patterns need one."
        )
        boresight0 = boresight0 or [0.0, 0.0, 1.0]
        self.rf_boresight_x = _spin(-1.0, 1.0, decimals=4, step=0.1, value=boresight0[0])
        self.rf_boresight_y = _spin(-1.0, 1.0, decimals=4, step=0.1, value=boresight0[1])
        self.rf_boresight_z = _spin(-1.0, 1.0, decimals=4, step=0.1, value=boresight0[2])
        self._rf_boresight_row = _hbox(self.rf_boresight_x, self.rf_boresight_y, self.rf_boresight_z)
        rf_form.addRow(self.rf_boresight_check, self._rf_boresight_row)
        self.rf_pattern_hint = QLabel()
        self.rf_pattern_hint.setWordWrap(True)
        set_role(self.rf_pattern_hint, tone="secondary")
        rf_form.addRow(self.rf_pattern_hint)
        self._rf_form = rf_form
        self.rf_pattern_combo.currentIndexChanged.connect(self._refresh_rf_pattern)
        self.tx_antenna_gain_dbi.valueChanged.connect(self._refresh_rf_pattern)
        self.rf_boresight_check.toggled.connect(self._rf_boresight_row.setEnabled)
        self._rf_boresight_row.setEnabled(self.rf_boresight_check.isChecked())
        self._refresh_rf_pattern()
        layout.addWidget(self.rf_link_group)

        data_handling0 = config.data_handling if config else None
        self.data_handling_group = QGroupBox("Data handling: instruments, memory and downlink")
        self.data_handling_group.setCheckable(True)
        self.data_handling_group.setChecked(data_handling0 is not None)
        self.data_handling_group.setToolTip(
            "Instruments write data into an onboard memory (Basilisk's simpleInstrument and "
            "partitionedStorageUnit); data a full memory cannot take is lost. With the RF link above "
            "ON, a transmitter (spaceToGroundTransmitter) sends it down at the link's data rate "
            "whenever the link to a ground station closes."
        )
        dh_form = QFormLayout(self.data_handling_group)
        self.dh_capacity_gbit = _spin(0.001, 1.0e6, decimals=3, step=1.0,
                                      value=data_handling0.storage_capacity_gbit if data_handling0 else 8.0)
        self.dh_capacity_gbit.setToolTip("Onboard memory for instrument data. 8 Gbit = 1 GB.")
        dh_form.addRow("Memory capacity [Gbit]", self.dh_capacity_gbit)
        self.dh_transmitter_power_w = _spin(0.0, 1.0e4, decimals=2, step=1.0,
                                            value=data_handling0.transmitter_power_w if data_handling0 else 0.0)
        self.dh_transmitter_power_w.setToolTip(
            "Electrical power the transmitter draws while it sends (needs the power budget). "
            "This is DC input power, not the RF output power above."
        )
        dh_form.addRow("Transmitter power draw [W]", self.dh_transmitter_power_w)
        self._new_instruments(data_handling0)
        dh_form.addRow("Instruments", self.dh_instruments)
        dh_hint = QLabel("Rates are constant: for an instrument that does not run all the time, give its "
                         "orbit-average rate. See User Manual, chapter 14, data handling.")
        dh_hint.setWordWrap(True)
        set_role(dh_hint, tone="secondary")
        dh_form.addRow(dh_hint)
        layout.addWidget(self.data_handling_group)

        # comms_pointing (Phase 6 audit fix): previously had NO editor
        # anywhere in this dialog -- opening then OK'ing a spacecraft that
        # already had it set (e.g. template 19's "leo-comms-1") silently
        # DELETED it, since to_dataclass() below always rebuilds a fresh
        # SpacecraftConfig from widget state alone. In Communications since
        # the sections were cut by subject (W0-1); its real conflict is with
        # fsw_mode (Attitude) -- comms_pointing OWNS attitude control via its own internal
        # Sun-pointing/ground-station-pointing arbitrator, so the two are
        # mutually exclusive (Scenario.validate() enforces this with a
        # specific error message, surfaced as-is by to_dataclass()'s own
        # config.validate() call rather than duplicated here -- same
        # not-cross-checked-here convention as every other group on this
        # dialog, e.g. momentum_dumping's actuator-kind requirement).
        cp0 = config.comms_pointing if config else None
        self.comms_pointing_group = QGroupBox("Comms pointing: Sun-pointing, ground station when in view")
        self.comms_pointing_group.setCheckable(True)
        self.comms_pointing_group.setToolTip(
            "Checking this ON makes this spacecraft automatically switch its attitude between "
            "Sun-pointing (normal operations) and ground-station-pointing (whenever it's in "
            "real, simulated access to the ground station below) – it builds and owns its own "
            "guidance internally, so 'FSW mode' (Attitude section) must be left at '(none)'. If "
            "'Extra power while pointing' below is > 0, this spacecraft's 'Power budget' (Power "
            "section) must also be configured."
        )
        self.comms_pointing_group.setChecked(cp0 is not None)
        # Collapsed to its title while unticked, so an unused group doesn't
        # fill the tab with disabled rows.
        cp_outer = QVBoxLayout(self.comms_pointing_group)
        self._cp_body = QWidget()
        self._cp_body.setObjectName("cpBody")
        cp_outer.addWidget(self._cp_body)
        cp_form = QFormLayout(self._cp_body)
        cp_form.setContentsMargins(0, 0, 0, 0)
        self.comms_pointing_group.toggled.connect(self._cp_body.setVisible)
        self._cp_body.setVisible(cp0 is not None)

        self.cp_ground_station_combo = ComboBox()
        self.cp_ground_station_combo.setToolTip(
            "The ground station this spacecraft points its antenna at whenever it has real, "
            "simulated access to it (engine.service's own groundLocation.GroundLocation access "
            "state – never a fixed, manually-specified time window)."
        )
        if self._ground_station_names:
            for gs_name in self._ground_station_names:
                self.cp_ground_station_combo.addItem(gs_name, userData=gs_name)
        else:
            self.cp_ground_station_combo.addItem("(add a ground station to this scenario first)", userData=None)
            self.cp_ground_station_combo.setEnabled(False)
        if cp0 is not None:
            gs_index = self.cp_ground_station_combo.findData(cp0.target_ground_station)
            if gs_index >= 0:
                self.cp_ground_station_combo.setCurrentIndex(gs_index)
            else:
                # Same stale-reference fallback as pk_chief_combo below --
                # cp0.target_ground_station doesn't match any current
                # ground station name (e.g. renamed/removed since this
                # config was saved). Surface it as its own selectable entry
                # so to_dataclass() still round-trips it (and validate()
                # catches it as a real error) unless the user picks a
                # different one.
                self.cp_ground_station_combo.addItem(
                    f"{cp0.target_ground_station} (not found in this scenario)",
                    userData=cp0.target_ground_station,
                )
                self.cp_ground_station_combo.setCurrentIndex(self.cp_ground_station_combo.count() - 1)
        cp_form.addRow("Ground station", self.cp_ground_station_combo)

        cp_boresight0 = cp0.antenna_boresight_b if cp0 else [0.0, 0.0, 1.0]
        self.cp_boresight_x = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_boresight0[0])
        self.cp_boresight_y = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_boresight0[1])
        self.cp_boresight_z = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_boresight0[2])
        _cp_boresight_tip = (
            "Unit vector (body frame) of the antenna's own pointing direction – this is the "
            "axis actually aimed at the ground station while comms-pointing mode is active."
        )
        for box in (self.cp_boresight_x, self.cp_boresight_y, self.cp_boresight_z):
            box.setToolTip(_cp_boresight_tip)
        for axis, box in zip("xyz", (self.cp_boresight_x, self.cp_boresight_y, self.cp_boresight_z)):
            box.setPrefix(f"{axis}  ")
        cp_form.addRow("Antenna boresight (body frame B)",
                        _hbox(self.cp_boresight_x, self.cp_boresight_y, self.cp_boresight_z))

        # sun_pointing_axis_b is Optional with a real semantic default
        # (falls back to the power panel's own normal, or [0,0,1] with no
        # power budget configured) -- same "tri-state: a checkbox gates
        # whether the typed value is even used" idiom as the other
        # checkable groups.
        self.cp_sun_axis_default_check = QCheckBox("Sun axis: use the solar-panel normal")
        self.cp_sun_axis_default_check.setChecked(cp0 is None or cp0.sun_pointing_axis_b is None)
        self.cp_sun_axis_default_check.toggled.connect(self._on_cp_sun_axis_default_toggled)
        cp_form.addRow(self.cp_sun_axis_default_check)
        cp_sun_axis0 = (cp0.sun_pointing_axis_b if cp0 and cp0.sun_pointing_axis_b else [0.0, 0.0, 1.0])
        self.cp_sun_axis_x = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_sun_axis0[0])
        self.cp_sun_axis_y = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_sun_axis0[1])
        self.cp_sun_axis_z = _spin(-1.0, 1.0, decimals=4, step=0.1, value=cp_sun_axis0[2])
        _cp_sun_axis_tip = (
            "Unit vector (body frame) aimed at the Sun during Sun-pointing mode. Only used when "
            "the checkbox above is OFF – set this to point a DIFFERENT body axis at the Sun "
            "than the power panel's own normal."
        )
        for box in (self.cp_sun_axis_x, self.cp_sun_axis_y, self.cp_sun_axis_z):
            box.setToolTip(_cp_sun_axis_tip)
        for axis, box in zip("xyz", (self.cp_sun_axis_x, self.cp_sun_axis_y, self.cp_sun_axis_z)):
            box.setPrefix(f"{axis}  ")
        cp_form.addRow("Axis to point at the Sun (body frame B)",
                        _hbox(self.cp_sun_axis_x, self.cp_sun_axis_y, self.cp_sun_axis_z))
        self._on_cp_sun_axis_default_toggled(self.cp_sun_axis_default_check.isChecked())

        self.cp_comms_power_w = _spin(0.0, 1.0e5, decimals=2, step=1.0,
                                       value=cp0.comms_power_w if cp0 else 0.0)
        self.cp_comms_power_w.setToolTip(
            "Additional electrical power drawn (on top of 'Power budget' bus idle power) for "
            "exactly as long as ground-station-pointing mode is actually active – a stand-in "
            "for a downlink transmitter's own power draw. Leave at 0 to model only the attitude "
            "-switching behavior with no extra power draw."
        )
        self.cp_comms_power_w.setSuffix(" W")
        cp_form.addRow("Extra power while pointing", self.cp_comms_power_w)
        # comms_pointing is the ALTERNATIVE to an FSW mode: the Attitude
        # section's hint says so whenever it is on (_refresh_fsw_hint).
        layout.addWidget(self.comms_pointing_group)
        self.comms_pointing_group.toggled.connect(self._refresh_fsw_hint)
        self._refresh_fsw_hint()
        layout.addStretch(1)

    def _build_propulsion_section(self, propulsion_tab: QWidget) -> None:
        """The Orbit control and propulsion section: station keeping, the
        formation and constellation controllers, constant thrust, the fuel
        tank and the delta-V and propellant budget inputs (ESA AD10)."""
        config = self._init_config
        layout = QVBoxLayout(propulsion_tab)
        self._build_keeping_groups(layout, config)
        self._build_formation_groups(layout, config)

        # Requires a "thruster" actuator on this spacecraft (see
        # schema.scenario.FuelTankConfig's docstring) -- same
        # not-cross-checked-here convention as momentum_dumping/
        # magnetic_momentum_management above.
        ft0 = config.fuel_tank if config else None
        self.fuel_tank_group = QGroupBox("Fuel tank (real propellant depletion for thrusters)")
        self.fuel_tank_group.setCheckable(True)
        self.fuel_tank_group.setToolTip(
            "Checking this ON adds a real Basilisk fuel-tank state effector: any 'thruster' "
            "actuator on this spacecraft draws propellant from it as it fires, and the "
            "spacecraft's own simulated mass (and center of mass, since the tank has a "
            "position) decreases as the tank drains – unlike station-keeping/constant-thrust's "
            "own simplified propellant bookkeeping above, this feeds back into the real "
            "simulated dynamics. REQUIRES a 'thruster' actuator configured in the "
            "Sensors and actuators section."
        )
        self.fuel_tank_group.setChecked(ft0 is not None)
        ft_form = QFormLayout(self.fuel_tank_group)
        self.ft_propellant_mass = _spin(0.0, 1.0e6, decimals=3, step=1.0,
                                          value=ft0.propellant_mass_kg if ft0 else 10.0)
        self.ft_propellant_mass.setToolTip("Propellant mass actually loaded in the tank at the epoch.")
        ft_form.addRow("Propellant mass [kg]", self.ft_propellant_mass)
        self.ft_max_propellant_mass = _spin(1.0e-6, 1.0e6, decimals=3, step=1.0,
                                              value=ft0.max_propellant_mass_kg if ft0 else 20.0)
        self.ft_max_propellant_mass.setToolTip(
            "The tank's physical capacity – must be at least as large as the propellant mass "
            "above (you can load a partially-full tank, never more than it can hold)."
        )
        ft_form.addRow("Tank capacity [kg]", self.ft_max_propellant_mass)
        tank_pos = ft0.tank_position_b_m if ft0 else [0.0, 0.0, 0.0]
        tank_pos_row = QHBoxLayout()
        self.ft_tank_pos_x = _spin(-1.0e3, 1.0e3, decimals=3, step=0.1, value=tank_pos[0])
        self.ft_tank_pos_y = _spin(-1.0e3, 1.0e3, decimals=3, step=0.1, value=tank_pos[1])
        self.ft_tank_pos_z = _spin(-1.0e3, 1.0e3, decimals=3, step=0.1, value=tank_pos[2])
        _ft_tank_pos_tip = (
            "Where the tank physically sits, in the spacecraft body frame (origin at the body "
            "reference point). As the tank drains, the spacecraft's real center of mass shifts "
            "slightly toward or away from this position – usually a small effect, more "
            "noticeable for a large tank far from the body's own center."
        )
        for box in (self.ft_tank_pos_x, self.ft_tank_pos_y, self.ft_tank_pos_z):
            box.setToolTip(_ft_tank_pos_tip)
        tank_pos_row.addWidget(self.ft_tank_pos_x)
        tank_pos_row.addWidget(self.ft_tank_pos_y)
        tank_pos_row.addWidget(self.ft_tank_pos_z)
        tank_pos_row_widget = QWidget()
        tank_pos_row_widget.setLayout(tank_pos_row)
        ft_form.addRow("Tank position r_TB_B [m] (body frame B)", tank_pos_row_widget)
        layout.addWidget(self.fuel_tank_group)

        self._new_budget_group()
        layout.addWidget(self.budget_group)
        layout.addStretch(1)

    def _build_keeping_groups(self, layout, config) -> None:
        """Orbit control and propulsion: station keeping, GEO station
        keeping and constant thrust (split from the section's builder for
        the complexity limit, C-7)."""
        sk0 = config.station_keeping if config else None
        self.station_keeping_group = QGroupBox("Station keeping (altitude maintenance, delta-V + fuel tracking)")
        self.station_keeping_group.setCheckable(True)
        self.station_keeping_group.setToolTip(
            "Checking this ON adds an automatic controller that fires a low-thrust reboost burn "
            "whenever this spacecraft's altitude decays too far below target, holding it there "
            "and tracking the delta-V/propellant spent doing so. Needs something to actually be "
            "shrinking the orbit to have any visible effect – turn on 'Enable atmospheric drag' "
            "above too, or this will simply never fire."
        )
        self.station_keeping_group.setChecked(sk0 is not None)
        sk_form = QFormLayout(self.station_keeping_group)
        self.sk_target_altitude_km = _spin(0.001, 1.0e6, decimals=3, step=10.0,
                                            value=sk0.target_altitude_km if sk0 else 500.0)
        self.sk_target_altitude_km.setToolTip(
            "Altitude above the central body's surface this controller tries to hold the "
            "spacecraft at, once decay has pulled it down by the deadband below."
        )
        self.sk_deadband_km = _spin(0.001, 1.0e5, decimals=3, step=0.5, value=sk0.deadband_km if sk0 else 1.0)
        self.sk_deadband_km.setToolTip(
            "How far altitude is allowed to decay below the target before a reboost burn "
            "starts (simple deadband/hysteresis control, not a continuous correction). "
            "Smaller = more frequent, smaller burns; larger = the orbit sags further between "
            "burns, closer to sawtooth decay/reboost."
        )
        self.sk_thrust_n = _spin(1.0e-6, 1.0e4, decimals=6, step=0.001, value=sk0.thrust_n if sk0 else 0.01)
        self.sk_thrust_n.setToolTip(
            "Reboost thruster's thrust level while actively firing (prograde, along the "
            "velocity direction). Higher thrust restores altitude faster but burns propellant "
            "faster for the same delta-V (see Isp below for the actual trade)."
        )
        self.sk_isp_s = _spin(1.0, 1.0e5, decimals=1, step=10.0, value=sk0.isp_s if sk0 else 1500.0)
        self.sk_isp_s.setToolTip(
            "Specific impulse – the thruster's propellant efficiency (effective exhaust "
            "velocity / g0). Higher Isp means less propellant burned for the same delta-V "
            "(~1500-2000 s is typical for an electric thruster; ~200-300 s for chemical)."
        )
        self.sk_propellant_kg = _spin(0.0, 1.0e5, decimals=3, step=0.1, value=sk0.propellant_kg if sk0 else 2.0)
        self.sk_propellant_kg.setToolTip(
            "Propellant mass available at the epoch, burned down by the rocket equation as "
            "reboost burns fire. Once depleted, this controller stops firing and the orbit is "
            "free to decay – watch for that in Results if the run is long enough."
        )
        self.sk_eclipse_sunlit_threshold = _spin(0.001, 1.0, decimals=4, step=0.01,
                                                   value=sk0.eclipse_sunlit_threshold if sk0 else 0.99)
        self.sk_eclipse_sunlit_threshold.setToolTip(
            "The real simulated shadow (eclipse) factor must be at or above this before a "
            "reboost burn is allowed to fire – a stand-in for a solar-electric bus that can't "
            "run its thruster off battery alone during eclipse. 1.0 = must be in full sunlight; "
            "lower values tolerate partial shadow (e.g. penumbra)."
        )
        self.sk_min_on_time_s = _spin(0.0, 86400.0, decimals=1, step=10.0,
                                      value=sk0.min_on_time_s if sk0 else 0.0)
        self.sk_min_on_time_s.setToolTip(
            "Shortest firing this thruster can make [s] – its minimum impulse bit is thrust x this. "
            "A firing, once started, always lasts at least this long; a correction needing less than "
            "half of one minimum firing is skipped, and one needing more is rounded up to it. 0 = an "
            "ideal thruster. Also applies to phasing-keeping burns on this spacecraft (same thruster). "
            "Electric thrusters are typically minutes, cold-gas/chemical ones milliseconds."
        )
        self.sk_eccentricity_neutral_check = QCheckBox("Eccentricity-neutral burns")
        self.sk_eccentricity_neutral_check.setChecked(bool(sk0.eccentricity_neutral_burns) if sk0 else False)
        self.sk_eccentricity_neutral_check.setToolTip(
            "Skips just enough sunlit arc that a long, eclipse-interrupted burn doesn't change the "
            "orbit's eccentricity (without this, a 15 km reboost of the formation template changed it "
            "by ~1e-3, more than doubling it). Burns take longer, for the same delta-V."
        )
        sk_form.addRow("Target altitude [km]", self.sk_target_altitude_km)
        sk_form.addRow("Deadband below target [km]", self.sk_deadband_km)
        sk_form.addRow("Reboost thrust [N]", self.sk_thrust_n)
        sk_form.addRow("Reboost thruster Isp [s]", self.sk_isp_s)
        sk_form.addRow("Propellant available [kg]", self.sk_propellant_kg)
        sk_form.addRow("Eclipse sunlit threshold [-]", self.sk_eclipse_sunlit_threshold)
        sk_form.addRow("Minimum thruster on-time [s]", self.sk_min_on_time_s)
        sk_form.addRow(self.sk_eccentricity_neutral_check)
        layout.addWidget(self.station_keeping_group)

        geo0 = config.geo_station_keeping if config else None
        self.geo_station_keeping_group = QGroupBox("GEO station keeping (east-west and north-south boxes)")
        self.geo_station_keeping_group.setCheckable(True)
        self.geo_station_keeping_group.setToolTip(
            "Keeps a geostationary satellite in its slot: along-track burns hold the longitude in its box, "
            "burns at the nodes keep the inclination under the limit. Earth only; replaces station keeping."
        )
        self.geo_station_keeping_group.setChecked(geo0 is not None)
        geo_form = QFormLayout(self.geo_station_keeping_group)
        self.geo_longitude_deg = _spin(-180.0, 360.0, decimals=3, step=1.0,
                                       value=geo0.target_longitude_deg if geo0 else 10.0)
        self.geo_longitude_deg.setToolTip("East longitude of the slot.")
        self.geo_deadband_deg = _spin(0.001, 5.0, decimals=3, step=0.01,
                                      value=geo0.longitude_deadband_deg if geo0 else 0.05)
        self.geo_deadband_deg.setToolTip("Half-width of the longitude box. Smaller = more east-west burns.")
        self.geo_inclination_max_deg = _spin(0.001, 10.0, decimals=3, step=0.01,
                                             value=geo0.inclination_max_deg if geo0 else 0.05)
        self.geo_inclination_max_deg.setToolTip("A north-south burn fires at the next node once this is passed.")
        self.geo_thrust_n = _spin(1.0e-4, 1.0e3, decimals=4, step=0.5, value=geo0.thrust_n if geo0 else 1.0)
        self.geo_isp_s = _spin(1.0, 1.0e5, decimals=1, step=10.0, value=geo0.isp_s if geo0 else 220.0)
        self.geo_isp_s.setToolTip("~220 s for hydrazine; electric thrusters are 1500 s and more.")
        self.geo_propellant_kg = _spin(0.0, 1.0e5, decimals=3, step=1.0,
                                       value=geo0.propellant_kg if geo0 else 50.0)
        geo_form.addRow("Slot longitude (east) [deg]", self.geo_longitude_deg)
        geo_form.addRow("Longitude box half-width [deg]", self.geo_deadband_deg)
        geo_form.addRow("Inclination limit [deg]", self.geo_inclination_max_deg)
        geo_form.addRow("Thrust [N]", self.geo_thrust_n)
        geo_form.addRow("Thruster Isp [s]", self.geo_isp_s)
        geo_form.addRow("Propellant available [kg]", self.geo_propellant_kg)
        layout.addWidget(self.geo_station_keeping_group)

        # Station keeping on a libration-point orbit (follow-up FU-LP, decisions LP-19 to LP-22).
        lsk0 = config.libration_station_keeping if config else None
        self.libration_station_keeping_group = QGroupBox("Libration station keeping (orbits around L1, L2, L3)")
        self.libration_station_keeping_group.setCheckable(True)
        self.libration_station_keeping_group.setToolTip(
            "Holds a libration-point orbit: at each planned time the smallest burn after which the orbit's next "
            "crossing of the rotating x-z plane is square, predicted with the real Earth, Moon and Sun. Needs a "
            "libration-point orbit around L1, L2 or L3, and the Sun and Moon as gravity bodies."
        )
        self.libration_station_keeping_group.setChecked(lsk0 is not None)
        lsk_form = QFormLayout(self.libration_station_keeping_group)
        self.lsk_thrust_n = _spin(1.0e-4, 1.0e3, decimals=4, step=0.5, value=lsk0.thrust_n if lsk0 else 1.0)
        self.lsk_isp_s = _spin(1.0, 1.0e5, decimals=1, step=10.0, value=lsk0.isp_s if lsk0 else 220.0)
        self.lsk_isp_s.setToolTip("~220 s for hydrazine; electric thrusters are 1500 s and more.")
        self.lsk_propellant_kg = _spin(0.0, 1.0e5, decimals=3, step=1.0,
                                       value=lsk0.propellant_kg if lsk0 else 20.0)
        self.lsk_min_delta_v_m_s = _spin(0.0, 100.0, decimals=4, step=0.01,
                                         value=lsk0.min_delta_v_m_s if lsk0 else 0.0)
        self.lsk_min_delta_v_m_s.setToolTip("A planned burn smaller than this is skipped.")
        self.lsk_interval_days = _spin(0.0, 365.0, decimals=2, step=1.0,
                                       value=(lsk0.maneuver_interval_days or 0.0) if lsk0 else 0.0)
        self.lsk_interval_days.setSpecialValueText("Automatic")
        self.lsk_interval_days.setToolTip(
            "Time between planned burns. Automatic: half the time in which the orbit's error grows by a factor "
            "of e (about 12 days on a Sun-Earth L2 halo, about 1 day on an Earth-Moon one).")
        lsk_form.addRow("Thrust [N]", self.lsk_thrust_n)
        lsk_form.addRow("Thruster Isp [s]", self.lsk_isp_s)
        lsk_form.addRow("Propellant available [kg]", self.lsk_propellant_kg)
        lsk_form.addRow("Smallest burn [m/s]", self.lsk_min_delta_v_m_s)
        lsk_form.addRow("Burn interval [days]", self.lsk_interval_days)
        layout.addWidget(self.libration_station_keeping_group)

        # Independent of station keeping above -- its own propellant
        # budget/tank (see ConstantThrustConfig's docstring). Available in
        # EITHER simulation mode (not restricted to orbit_only): a
        # continuous, always-on thrust with a fixed direction in a
        # ROTATING orbit frame (VNB or RTN, re-evaluated every tick), for
        # delta-V/propellant budgeting without needing a burn trigger.
        ct0 = config.constant_thrust if config else None
        self.constant_thrust_group = QGroupBox("Constant thrust (continuous, orbit-frame-relative)")
        self.constant_thrust_group.setCheckable(True)
        self.constant_thrust_group.setToolTip(
            "Checking this ON fires a continuous, always-on thruster whose direction is fixed "
            "relative to the orbit (not a fixed inertial direction, so it doesn't drift as the "
            "spacecraft moves) – e.g. a constant prograde or out-of-plane push, with its own "
            "independent delta-V/propellant budget. Works in either simulation mode (no "
            "attitude model needed), unlike the station-keeping controller above."
        )
        self.constant_thrust_group.setChecked(ct0 is not None)
        ct_form = QFormLayout(self.constant_thrust_group)
        self.ct_frame_combo = ComboBox()
        self.ct_frame_combo.addItems(list(SUPPORTED_THRUST_FRAMES))
        self.ct_frame_combo.setToolTip(
            "VNB: V=velocity direction, N=orbit normal, B=V x N.\n"
            "RTN: R=radial (outward), T=N x R (in-plane, ⊥ R), N=orbit normal.\n"
            "Re-evaluated every tick from the spacecraft's current state."
        )
        if ct0 is not None:
            index = self.ct_frame_combo.findText(ct0.frame)
            if index >= 0:
                self.ct_frame_combo.setCurrentIndex(index)
        ct_form.addRow("Frame", self.ct_frame_combo)
        ct_dir0 = ct0.direction if ct0 else [1.0, 0.0, 0.0]
        self.ct_dir_x = _spin(-1.0, 1.0, decimals=6, step=0.1, value=ct_dir0[0])
        self.ct_dir_y = _spin(-1.0, 1.0, decimals=6, step=0.1, value=ct_dir0[1])
        self.ct_dir_z = _spin(-1.0, 1.0, decimals=6, step=0.1, value=ct_dir0[2])
        _ct_dir_tip = (
            "Unit vector giving the thrust direction, in the rotating Frame selected above – "
            "re-evaluated every tick from the spacecraft's current state, so this stays e.g. "
            "'always prograde' rather than drifting the way a fixed inertial vector would. "
            "[1,0,0] in VNB is pure prograde (raises the orbit); [0,0,1] in either frame is "
            "pure out-of-plane (changes inclination/RAAN, not altitude)."
        )
        for box in (self.ct_dir_x, self.ct_dir_y, self.ct_dir_z):
            box.setToolTip(_ct_dir_tip)
        ct_form.addRow("Direction [-] (3 components, in Frame above)",
                        _hbox(self.ct_dir_x, self.ct_dir_y, self.ct_dir_z))
        self.ct_thrust_n = _spin(1.0e-6, 1.0e4, decimals=6, step=0.001, value=ct0.thrust_n if ct0 else 0.01)
        self.ct_thrust_n.setToolTip("Constant thrust magnitude, always firing in Direction above.")
        ct_form.addRow("Thrust [N]", self.ct_thrust_n)
        self.ct_isp_s = _spin(1.0, 1.0e5, decimals=1, step=10.0, value=ct0.isp_s if ct0 else 1500.0)
        self.ct_isp_s.setToolTip(
            "Specific impulse – propellant efficiency (effective exhaust velocity / g0). "
            "Higher Isp burns less propellant for the same thrust/duration."
        )
        ct_form.addRow("Thruster Isp [s]", self.ct_isp_s)
        self.ct_propellant_kg = _spin(0.0, 1.0e5, decimals=3, step=0.1, value=ct0.propellant_kg if ct0 else 2.0)
        self.ct_propellant_kg.setToolTip(
            "Propellant mass available at the epoch – once depleted (by the rocket equation, "
            "tracked every tick), this thruster stops firing on its own."
        )
        ct_form.addRow("Propellant available [kg]", self.ct_propellant_kg)
        layout.addWidget(self.constant_thrust_group)

    def _build_formation_groups(self, layout, config) -> None:
        """Orbit control and propulsion: phasing keeping and the ROE
        formation, which fire the station-keeping thruster."""
        # Requires station keeping above -- shares one physical thruster/tank
        # (see schema.scenario.PhasingKeepingConfig's docstring), so this has
        # no thrust/Isp/propellant fields of its own.
        pk0 = config.phasing_keeping if config else None
        self.phasing_keeping_group = QGroupBox("Phasing keeping (constellation-wide, vs. a chief spacecraft)")
        self.phasing_keeping_group.setCheckable(True)
        self.phasing_keeping_group.setToolTip(
            "Checking this ON holds this spacecraft's along-track spacing from a 'chief' "
            "spacecraft at a target distance – by default via an occasional drift-orbit maneuver "
            "(a small, temporary altitude offset, let it drift, then a restoring burn), or by one "
            "of Basilisk's formation-flying control laws (see 'Control law') – useful for "
            "spreading satellites evenly around the SAME orbital plane, e.g. a Walker "
            "constellation. REQUIRES 'Station keeping' above to also be enabled: both share "
            "one physical thruster/propellant tank, with altitude-keeping taking priority if "
            "both want to fire on the same tick. While this is on, that station keeping holds "
            "altitude RELATIVE TO THE CHIEF (it mirrors the chief's reboosts; its target "
            "altitude is ignored and its deadband is measured below the chief); with a Basilisk "
            "law it never fires on its own, the law follows the chief instead. Give the "
            "chief its own station keeping. Needs a chief spacecraft in the same scenario "
            "sharing this one's orbital plane and altitude."
        )
        self.phasing_keeping_group.setChecked(pk0 is not None)
        pk_form = QFormLayout(self.phasing_keeping_group)

        self.pk_chief_combo = ComboBox()
        self.pk_chief_combo.setToolTip(
            "The reference spacecraft this one's along-track spacing is measured and held "
            "relative to. Must share this spacecraft's orbital plane and altitude for the "
            "measurement to mean anything."
        )
        if self._other_spacecraft_names:
            for other_name in self._other_spacecraft_names:
                self.pk_chief_combo.addItem(other_name, userData=other_name)
        else:
            self.pk_chief_combo.addItem("(add another spacecraft to this scenario first)", userData=None)
            self.pk_chief_combo.setEnabled(False)
        pk_form.addRow("Chief spacecraft", self.pk_chief_combo)
        self._pk_form = pk_form

        # engine.formation_control: Basilisk's own formation-flying laws as
        # alternatives to the drift-orbit controller.
        self.pk_control_law_combo = ComboBox()
        for label, law in (("Drift orbit (occasional burns)", "drift_orbit"),
                           ("Mean orbital elements (Basilisk meanOEFeedback)", "mean_oe"),
                           ("Hill-frame PD (Basilisk hillFrameRelativeControl)", "hill_pd")):
            self.pk_control_law_combo.addItem(label, userData=law)
        self.pk_control_law_combo.setToolTip(
            "Drift orbit: a few planned burns when the separation leaves its tolerance.\n"
            "Mean orbital elements: continuous feedback on all six mean elements; holds the "
            "separation to tens of metres, for far more delta-V (template 05: 3.3 m/s in 90 days "
            "against 0.014 m/s for the drift orbit). Earth with J2 only.\n"
            "Hill-frame PD: holds a fixed point next to the chief; for close formations "
            "(about a kilometre) with enough thrust – it fires all the time and can diverge "
            "if the thruster saturates.\n"
            "See User Manual, 'Formation control laws'."
        )
        pk_form.addRow("Control law", self.pk_control_law_combo)

        self._new_target_separations(pk0)
        pk_form.addRow("Target separation", self.pk_target_separations)
        self.pk_reconfiguration_interval_days = _spin(
            0.0, 1.0e5, decimals=2, step=1.0, value=pk0.reconfiguration_interval_days if pk0 else 90.0)
        self.pk_reconfiguration_interval_days.setToolTip(
            "How often the target separation advances to the next entry in the list above. "
            "Ignored (no effect) when only one separation is given."
        )
        pk_form.addRow("Reconfiguration interval [days] (with 2+ stages)",
                        self.pk_reconfiguration_interval_days)
        self.pk_tolerance_fraction = _spin(0.001, 1.0, decimals=4, step=0.01,
                                            value=pk0.tolerance_fraction if pk0 else 0.10)
        self.pk_tolerance_fraction.setToolTip(
            "How far the real separation must drift off target (as a fraction of the current "
            "target) before a correction maneuver starts. Wider = fewer, larger corrections; "
            "narrower = tighter formation-keeping at the cost of firing more often – there's "
            "no single right answer, it depends on the mission's own tolerance for drift."
        )
        pk_form.addRow("Trigger tolerance [-] (fraction of target)", self.pk_tolerance_fraction)
        self.pk_restore_tolerance_fraction = _spin(0.001, 1.0, decimals=4, step=0.01,
                                                     value=pk0.restore_tolerance_fraction if pk0 else 0.02)
        self.pk_restore_tolerance_fraction.setToolTip(
            "Once a correction is underway, how close to the target counts as 'close enough, "
            "stop drifting' and settle back onto the target orbit – tighter than the trigger "
            "tolerance above, since this is the actual precision the correction aims for."
        )
        pk_form.addRow("Restore tolerance [-] (fraction of target)", self.pk_restore_tolerance_fraction)
        self.pk_correction_window_days = _spin(0.1, 1.0e4, decimals=2, step=1.0,
                                                value=pk0.correction_window_days if pk0 else 3.0)
        self.pk_correction_window_days.setToolTip(
            "Target time to null a freshly-triggered phasing error – sets how aggressive the "
            "temporary drift-orbit altitude offset needs to be (a shorter window needs a "
            "bigger, faster offset). Delta-V scales roughly as 1 / window: at ~550 km, closing "
            "50 km takes ~0.13 m/s in 3 days, ~0.38 m/s in 1 day."
        )
        pk_form.addRow("Correction window [days]", self.pk_correction_window_days)
        self.pk_max_drift_days = _spin(0.1, 1.0e4, decimals=2, step=1.0,
                                        value=pk0.max_drift_days if pk0 else 90.0)
        self.pk_max_drift_days.setToolTip(
            "Safety cap: the drift-orbit coast phase is never allowed to run longer than this, "
            "even if the correction hasn't finished – bounds how long this spacecraft can "
            "spend off its nominal orbit at once."
        )
        pk_form.addRow("Max drift coast [days]", self.pk_max_drift_days)
        self.pk_max_delta_sma_km = _spin(0.001, 1.0e4, decimals=4, step=0.1,
                                          value=pk0.max_delta_semi_major_axis_km if pk0 else 3.0)
        self.pk_max_delta_sma_km.setToolTip(
            "Safety clamp: the temporary semi-major-axis offset used to drift into position is "
            "never allowed to exceed this – bounds how far the orbit is allowed to change "
            "during a correction."
        )
        pk_form.addRow("Max drift-orbit SMA offset [km]", self.pk_max_delta_sma_km)
        self.pk_mean_oe_gain = _spin(1.0e-3, 1.0e9, decimals=1, step=500.0,
                                      value=pk0.mean_oe_gain if pk0 else 2500.0)
        self.pk_mean_oe_gain.setToolTip(
            "meanOEFeedback's gain on every mean-element error, per kg of spacecraft (the "
            "module outputs a force). 2500 pulls a 5 km error in within a day at 550 km; "
            "a tenth of it is slow, ten times it costs more to hold."
        )
        pk_form.addRow("Element gain [m^2/s^3 per kg]", self.pk_mean_oe_gain)
        self.pk_hill_position_gain = _spin(1.0e-12, 1.0, decimals=7, step=1.0e-6,
                                            value=pk0.hill_position_gain if pk0 else 2.0e-6)
        self.pk_hill_position_gain.setToolTip(
            "Position gain K (same on all three Hill axes). The command is K x position error, "
            "so keep it under the thruster's acceleration for the errors you expect."
        )
        pk_form.addRow("Position gain K [1/s^2]", self.pk_hill_position_gain)
        self.pk_hill_velocity_gain = _spin(1.0e-9, 10.0, decimals=5, step=1.0e-4,
                                            value=pk0.hill_velocity_gain if pk0 else 2.0e-3)
        self.pk_hill_velocity_gain.setToolTip(
            "Velocity gain P (same on all three axes); about 2 x sqrt(K) for a well-damped hold."
        )
        pk_form.addRow("Velocity gain P [1/s]", self.pk_hill_velocity_gain)
        law_index = self.pk_control_law_combo.findData(pk0.control_law if pk0 else "drift_orbit")
        self.pk_control_law_combo.setCurrentIndex(max(law_index, 0))
        self.pk_control_law_combo.currentIndexChanged.connect(self._show_phasing_law_fields)
        self._show_phasing_law_fields()
        if pk0 is not None:
            chief_index = self.pk_chief_combo.findData(pk0.chief_spacecraft)
            if chief_index >= 0:
                self.pk_chief_combo.setCurrentIndex(chief_index)
            else:
                # pk0.chief_spacecraft doesn't match any current spacecraft
                # name (e.g. that spacecraft was renamed or removed since
                # this config was saved). Silently falling back to index 0
                # would swap the chief to whichever spacecraft happens to
                # be first -- wrong, and invisible to the user. Surface the
                # stale name as its own selectable entry instead, so
                # to_dataclass() below still round-trips it (and
                # SpacecraftConfig.validate()/Scenario.validate() catch it
                # as a real error) unless the user explicitly picks a
                # different chief.
                self.pk_chief_combo.addItem(f"{pk0.chief_spacecraft} (not found in this scenario)",
                                             userData=pk0.chief_spacecraft)
                self.pk_chief_combo.setCurrentIndex(self.pk_chief_combo.count() - 1)
        layout.addWidget(self.phasing_keeping_group)

        # schema.scenario.RoeFormationConfig: like phasing keeping, it fires
        # the station-keeping thruster and has no thruster fields of its own.
        roe0 = config.roe_formation if config else None
        self.roe_formation_group = QGroupBox("ROE formation (relative orbital elements)")
        self.roe_formation_group.setCheckable(True)
        self.roe_formation_group.setToolTip(
            "Checking this ON holds this spacecraft in a formation around a 'chief' spacecraft, given as "
            "relative orbital elements (ROE): an along-track offset, an ellipse of radial and cross-track "
            "motion around it, and a relative semi-major axis. A schedule of targets moves the formation, "
            "e.g. from an approach to a passively safe helix. REQUIRES 'Station keeping' above (it fires that "
            "thruster and uses its tank) and cannot be combined with 'Phasing keeping'. Needs a near-circular "
            "chief (eccentricity up to 0.01) around Earth with J2 in the gravity model."
        )
        self.roe_formation_group.setChecked(roe0 is not None)
        roe_form = QFormLayout(self.roe_formation_group)
        self._roe_form = roe_form
        self.roe_chief_spacecraft_combo = ComboBox()
        self.roe_chief_spacecraft_combo.setToolTip("The spacecraft the relative orbital elements are measured from.")
        if self._other_spacecraft_names:
            for other_name in self._other_spacecraft_names:
                self.roe_chief_spacecraft_combo.addItem(other_name, userData=other_name)
        else:
            self.roe_chief_spacecraft_combo.addItem("(add another spacecraft to this scenario first)", userData=None)
            self.roe_chief_spacecraft_combo.setEnabled(False)
        if roe0 is not None:
            chief_index = self.roe_chief_spacecraft_combo.findData(roe0.chief_spacecraft)
            if chief_index < 0:  # a stale name stays visible, as for phasing keeping's chief
                self.roe_chief_spacecraft_combo.addItem(f"{roe0.chief_spacecraft} (not found in this scenario)",
                                                        userData=roe0.chief_spacecraft)
                chief_index = self.roe_chief_spacecraft_combo.count() - 1
            self.roe_chief_spacecraft_combo.setCurrentIndex(chief_index)
        roe_form.addRow("Chief spacecraft", self.roe_chief_spacecraft_combo)
        self.roe_control_law_combo = ComboBox()
        for label, law in (("Impulsive burns (planned with the J2 model)", "impulsive"),
                           ("Continuous (Basilisk meanOEFeedback)", "continuous")):
            self.roe_control_law_combo.addItem(label, userData=law)
        self.roe_control_law_combo.setToolTip(
            "Impulsive burns: when the mean ROE leave their tolerances, a few short burns at planned points of "
            "the orbit (along-track pairs for the relative semi-major axis and eccentricity vector, one "
            "cross-track burn for the inclination vector) and a drift for the along-track offset.\n"
            "Continuous: Basilisk's mean orbital element feedback, which fires most of the time for a tighter "
            "hold and more delta-V.")
        roe_form.addRow("Control law", self.roe_control_law_combo)
        self._new_roe_targets(roe0)
        roe_form.addRow("Targets", self.roe_targets)
        tolerance0 = roe0.tolerance_m if roe0 else [2.0, 20.0, 10.0, 10.0]  # [m]
        self.roe_tolerance_m = QWidget()
        tolerance_row = QHBoxLayout(self.roe_tolerance_m)
        tolerance_row.setContentsMargins(0, 0, 0, 0)
        self.roe_tolerance_spins = []
        for label, value in zip(("δa", "δλ", "|δe|", "|δi|"), tolerance0):
            spin = _spin(1.0e-3, 1.0e6, decimals=2, step=1.0, value=value)
            spin.setPrefix(f"{label} ")
            spin.setSuffix(" m")
            tolerance_row.addWidget(spin)
            self.roe_tolerance_spins.append(spin)
        tolerance_row.addStretch(1)
        self.roe_tolerance_m.setToolTip(
            "How far each part of the mean ROE (times the chief's semi-major axis) may stray from the target "
            "before burns are planned: the relative semi-major axis, the along-track offset, and the size of "
            "the eccentricity and inclination vector errors.")
        roe_form.addRow("Tolerances [m]", self.roe_tolerance_m)
        self.roe_correction_window_days = _spin(0.01, 1.0e3, decimals=2, step=0.5,
                                                value=roe0.correction_window_days if roe0 else 1.0)
        self.roe_correction_window_days.setToolTip(
            "Time to bring the along-track offset back by drifting (a small relative semi-major axis). "
            "Shorter needs a larger drift, capped by 'Max drift' below.")
        roe_form.addRow("Correction window [days]", self.roe_correction_window_days)
        self.roe_max_drift_m = _spin(1.0e-3, 1.0e5, decimals=2, step=10.0, value=roe0.max_drift_m if roe0 else 100.0)
        self.roe_max_drift_m.setToolTip(
            "Largest relative semi-major axis (times the chief's) held while drifting; a larger correction "
            "then takes longer than the window.")
        roe_form.addRow("Max drift [m]", self.roe_max_drift_m)
        self.roe_max_burn_fraction_of_orbit = _spin(
            1.0e-3, 0.5, decimals=3, step=0.01, value=roe0.max_burn_fraction_of_orbit if roe0 else 0.1)
        self.roe_max_burn_fraction_of_orbit.setToolTip(
            "A burn longer than this fraction of an orbit is split over several orbits, so each part stays "
            "close to the impulse it was planned as.")
        roe_form.addRow("Max burn length [-] (fraction of an orbit)", self.roe_max_burn_fraction_of_orbit)
        self.roe_differential_drag = QCheckBox("Compensate differential drag")
        self.roe_differential_drag.setChecked(bool(roe0.differential_drag) if roe0 else True)
        self.roe_differential_drag.setToolTip(
            "When the two spacecraft feel different drag (different mass, area or drag coefficient), the "
            "relative semi-major axis decays steadily and the along-track offset runs away. With this on, the "
            "guidance measures that decay and sets the relative semi-major axis so the offset swings evenly "
            "about its target between corrections: fewer burns, less delta-V. Twin spacecraft see no decay "
            "worth compensating, and nothing changes for them.")
        roe_form.addRow(self.roe_differential_drag)
        self.roe_drag_estimate_window_days = _spin(0.1, 100.0, decimals=2, step=0.5,
                                                   value=roe0.drag_estimate_window_days if roe0 else 1.0)
        self.roe_drag_estimate_window_days.setToolTip(
            "How far back the decay is measured. Longer smooths the estimate; shorter follows changes in "
            "solar activity sooner. It is used once four orbits of data are in.")
        roe_form.addRow("Drag estimate window [days]", self.roe_drag_estimate_window_days)
        self.roe_differential_drag.toggled.connect(self.roe_drag_estimate_window_days.setEnabled)
        self.roe_drag_estimate_window_days.setEnabled(self.roe_differential_drag.isChecked())
        self.roe_continuous_gain = _spin(1.0e-3, 1.0e9, decimals=1, step=5000.0,
                                         value=roe0.continuous_gain if roe0 else 25000.0)
        self.roe_continuous_gain.setToolTip(
            "meanOEFeedback's gain on every mean-element error, per kg of spacecraft, as for phasing keeping's "
            "'Element gain'. 25000 holds a few-hundred-metre formation within a few metres; phasing keeping's "
            "2500 lets metre-scale errors grow to tens of metres.")
        roe_form.addRow("Element gain [m^2/s^3 per kg]", self.roe_continuous_gain)
        self.roe_target_refresh_s = _spin(1.0, 1.0e5, decimals=1, step=60.0,
                                          value=roe0.target_refresh_s if roe0 else 600.0)
        self.roe_target_refresh_s.setToolTip(
            "How often the element target is recomputed from the chief's mean elements, which J2 turns.")
        roe_form.addRow("Target refresh [s]", self.roe_target_refresh_s)
        law_index = self.roe_control_law_combo.findData(roe0.control_law if roe0 else "impulsive")
        self.roe_control_law_combo.setCurrentIndex(max(law_index, 0))
        self.roe_control_law_combo.currentIndexChanged.connect(self._show_roe_law_fields)
        self._show_roe_law_fields()
        layout.addWidget(self.roe_formation_group)

    def _build_budgets_summary(self, layout, config) -> None:
        """A read-only summary of the spacecraft's ``budgets`` section (the
        equipment list, the system modes; schema.budgets), shown only when
        it has one: the place a problem in the section opens (decision
        B-15). Spacecraft model › Equipment list edits the section."""
        budgets = config.budgets if config is not None else None
        self.budgets_group = QGroupBox("Equipment list and power modes")
        form = QFormLayout(self.budgets_group)
        self.budgets_items = QLabel(str(len(budgets.equipment)) if budgets else "0")
        self.budgets_modes = QLabel(str(len(budgets.modes)) if budgets else "0")
        self.budgets_buses = QLabel(str(len(budgets.buses)) if budgets else "0")
        self.budgets_version = QLabel(str(budgets.version) if budgets else "")
        form.addRow("Equipment items", self.budgets_items)
        form.addRow("System modes", self.budgets_modes)
        form.addRow("Buses", self.budgets_buses)
        form.addRow("Section version", self.budgets_version)
        form.addRow(set_role(QLabel("Edit it under Model › Equipment list (Ctrl+5). The run does not use it."),
                             tone="secondary"))
        layout.addWidget(self.budgets_group)  # parent it first: shown parentless it would be a window
        self.budgets_group.setVisible(budgets is not None)

    # Groups orbit_only turns off and hides, each once its section is built:
    # (attribute, turn off, hide). momentum_dumping, magnetic_momentum_
    # management and fuel_tank all require actuator kinds that can only be
    # added in the hidden Sensors and actuators section -- leaving them
    # checkable would be a dead end (OK always fails validation with no way
    # back to fix it here), as for power_group. comms_pointing needs
    # attitude control to mean anything (to_dataclass() also force-clears
    # it to None in the _orbit_only branch); it is hidden since it moved
    # from the hidden Attitude section to Communications (W0-1). Solar array
    # flexing moves the attitude, which orbit_only does not simulate;
    # facets follow the attitude too (Scenario.validate() rejects them),
    # and a satellite of the gallery (Choose a satellite...) brings a facet model
    # along. Navigation errors perturb only attitude flight software, so
    # they are hidden in Navigation as they were in the hidden attitude
    # section; the presets bring them along since the template detail wave
    # 1 (decision TD-W1-1).
    _ORBIT_ONLY_GROUPS = (("power_group", True, True), ("momentum_dumping_group", True, True),
                          ("magnetic_momentum_management_group", True, True), ("detumble_group", True, True),
                          ("fuel_tank_group", True, True),
                          ("comms_pointing_group", True, True), ("navigation_error_group", True, True),
                          ("solar_array_group", False, True), ("slosh_group", False, True),
                          ("facet_group", False, True), ("arms_group", False, True), ("model_analyses_group", True, True),
                          ("thermal_group", True, True))

    def _apply_orbit_only(self) -> None:
        """Turn off and hide the groups orbit_only has no use for, in the
        sections built so far."""
        built = self.__dict__
        for name, turn_off, hide in self._ORBIT_ONLY_GROUPS:
            if name in built and name not in self._orbit_only_done:
                self._orbit_only_done.add(name)
                if turn_off:
                    built[name].setChecked(False)
                if hide:
                    built[name].setVisible(False)

    def _tag_fields(self) -> None:
        """Tag the widgets built so far with their scenario field
        (gui.field_paths)."""
        built = vars(self)  # the C++ pages have marked their own
        tag_fields(self, _FIELD_PATHS, {name: path for name, path in _FIELD_SCOPES.items()
                                        if isinstance(built.get(name), QWidget) and own_tag(built[name]) is None})
        for channel, unit in ((row[0], row[2]) for row in self._NAV_ROWS):
            suffix = unit.replace("/", "_")
            for spin, part in zip(self.__dict__.get("nav_spins", {}).get(channel, ()), ("step", "bound")):
                tag(spin, f"navigation_error.{channel}_{part}_{suffix}")

    def build_sections(self, through: str | None = None) -> None:
        """Build the sections not built yet, in the order the form always
        built them, up to and including ``through`` (None: all of them)."""
        while self._pending_sections and not self._building_section:
            title, build = self._pending_sections.pop(0)
            page = self._section_pages[title]
            self._building_section = True
            try:
                native = spacecraft_native_pages.build(self, title, page, _FIELD_PATHS)
                if not native:
                    build(page)
            finally:
                self._building_section = False
            if self._orbit_only:
                self._apply_orbit_only()
            if self._finish_each_section:
                if page.layout() is not None:  # the page's content at the page inset (UI audit UI-16)
                    page.layout().setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
                if not native:  # a C++ page is finished
                    finish_form(page)  # units in the fields, optional groups collapse (M4a)
            self._tag_fields()
            self.section_built.emit(page)
            if title == through:
                break

    def all_sections_built(self) -> bool:
        """Whether no section waits to be built."""
        return not self._pending_sections

    def _build_next_section(self) -> None:
        """One more section, then the next on the following turn."""
        if self._pending_sections:
            self.build_sections(self._pending_sections[0][0])
        if self._pending_sections:
            QTimer.singleShot(0, self, self._build_next_section)

    def _on_section_shown(self, index: int) -> None:
        if self._pending_sections:
            self.build_sections(self.tabs.tabText(index))

    def __getattr__(self, name: str):
        # A field of a section not built yet (a page's form builds them one
        # at a time): build the rest, then look again. Every reader --
        # to_dataclass(), field_widget(), a signal handler -- sees the whole
        # form, as when it was built at once.
        state = self.__dict__
        if state.get("_pending_sections") and not state.get("_building_section") and not state.get("_only_built"):
            self.build_sections()
            return getattr(self, name)
        raise AttributeError(f"{type(self).__name__!r} object has no attribute {name!r}")


    def _on_name_changed(self, text: str) -> None:
        """Live, per-keystroke feedback (theme.py's ``[state="error"]``
        red-border rule, via gui.feedback) for the one field whose
        validity this dialog can check WITHOUT a full
        :meth:`to_dataclass` call -- ``self._other_spacecraft_names`` is
        already known at construction time. Catches the exact mistake
        (an empty or duplicate name) before the user even reaches OK,
        rather than only after :meth:`_on_accept` rejects it.
        """
        name = text.strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
        elif name in self._other_spacecraft_names:
            mark_invalid(self.name_edit, f"A spacecraft named {name!r} already exists")
        else:
            clear_invalid(self.name_edit)

    def _on_accept(self) -> None:
        # Real UX bug this used to have: an empty/duplicate name wasn't
        # checked HERE at all -- to_dataclass() doesn't care, so accept()
        # always succeeded, the dialog closed, and only THEN did the
        # caller (_on_add/_on_edit) notice the
        # duplicate and show a QMessageBox -- by which point the dialog
        # was already gone and every edit the user just made was silently
        # discarded. Checking it here, before accept(), keeps the dialog
        # (and the user's edits) open so they can just fix the name.
        name = self.name_edit.text().strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
            self.name_edit.setFocus()
            return
        if name in self._other_spacecraft_names:
            mark_invalid(self.name_edit, f"A spacecraft named {name!r} already exists")
            self.name_edit.setFocus()
            return
        try:
            self.to_dataclass()
        except ScenarioValidationError as exc:
            location = locate(str(exc), [name])
            self.show_problem(location.path if location is not None and location.area == SPACECRAFT else "",
                              str(exc))
            return
        except ValueError as exc:
            show_dialog_error(self, f"This spacecraft is not valid: {exc}")
            return
        self.accept()

    def field_widget(self, path: str) -> QWidget | None:
        """The widget for the spacecraft field at ``path`` ("dry_mass_kg",
        "station_keeping.thrust_n", "orbit.eccentricity"), its section's
        box when the field has none of its own, or None."""
        parts = path.split(".") if path else []
        if not parts:
            return None
        top, leaf = parts[0].split("[")[0], parts[-1].split("[")[0]
        if top == "orbit":
            return getattr(self.orbit_widget, _ORBIT_WIDGETS.get(leaf, "type_combo"), None)
        if top == "navigation_error" and len(parts) == 2:
            if leaf == "seed":
                return self.nav_seed
            if leaf == "blinded_drift_deg_h":
                return self.nav_blinded_drift
            spins = self.nav_spins.get(leaf.split("_")[0])
            if spins is not None:
                return spins[0] if "_step_" in leaf else spins[1]
        if top == "propellant_budget" and len(parts) == 2:
            widget = self.budget_group.field_widget(leaf)
            if widget is not None:
                return widget
        if top == "model_analyses" and len(parts) >= 2:
            widget = self.model_analyses_group.field_widget(parts[1].split("[")[0])
            if widget is not None:
                return widget
        if top == "thermal":
            widget = self.thermal_group.field_widget(parts[1]) if len(parts) >= 2 else None
            return widget if widget is not None else self.thermal_group
        prefix = _SECTION_PREFIXES.get(top, "")
        names = [_FIELD_WIDGETS.get(path), _FIELD_WIDGETS.get(top) if len(parts) == 1 else None,
                 prefix + leaf, leaf, leaf + "_check", leaf + "_combo", prefix + leaf + "_combo",
                 _FIELD_WIDGETS.get(top), top + "_group"]
        for name in names:
            widget = getattr(self, name, None) if name else None
            widget = getattr(widget, "editor", widget)  # the rows of parameters of a C++ page (NativeParams)
            if isinstance(widget, QWidget):
                return widget
        return None

    def field_title(self, code: str) -> str:
        """The form's title for the field ``code`` names ("Station keeping:
        Reboost thrust [N]" for "station_keeping.thrust_n"), or "". An
        orbit message names its fields bare ("semi_major_axis_km") and its
        type by code ("classical_elements")."""
        known = _title_without_form(code)
        if known is not None:
            return known
        if code.split(".")[0] in _ORBIT_WIDGETS and "." not in code:
            code = f"orbit.{code}"
        top = code.split(".")[0]
        widget = self.field_widget(code)
        if isinstance(widget, QGroupBox) and "." in code:  # a field of a section without its own widget
            return ""
        if top == "orbit":  # the message starts with the orbit already; a vector's widget is its x box
            return field_title(widget).rpartition(": ")[2].replace(" X [", " [")
        return field_title(widget)

    def problem_text(self, message: str) -> str:
        """``message`` with its field codes as this form's titles, and the
        scenario's codes it names ("sim_settings.duration_days") as
        :attr:`other_titles` gives them. "orbit: classical_elements orbit:
        ..." reads "Orbit (Classical elements): ..."."""
        return _problem_text(message, self.field_title, self.other_titles)

    def tab_page(self, title: str) -> QWidget | None:
        """The page of the tab named ``title``, or None."""
        index = next((i for i in range(self.tabs.count()) if self.tabs.tabText(i) == title), -1)
        return self.tabs.widget(index) if index >= 0 else None

    def tab_of_field(self, path: str) -> str | None:
        """The title of the tab with the field at ``path``, or None: also
        when its section is not built yet (this builds none, unlike
        :meth:`field_widget`: the tree's counts can wait, decision
        RESP-5)."""
        self._only_built = True
        try:
            return self.tab_of(self.field_widget(path))
        except AttributeError:  # a field of a section not built yet
            if not self._pending_sections:
                raise
            return None
        finally:
            self._only_built = False

    def show_tab(self, title: str) -> None:
        page = self.tab_page(title)
        if page is not None:
            self.tabs.setCurrentWidget(page)

    def tab_of(self, widget: QWidget | None) -> str | None:
        """The title of the tab holding ``widget``, or None."""
        for index in range(self.tabs.count()):
            page = self.tabs.widget(index)
            if widget is not None and (page is widget or page.isAncestorOf(widget)):
                return self.tabs.tabText(index)
        return None

    def clear_problem(self) -> None:
        """Hide the banner and unmark the field :meth:`show_problem` marked."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        self.problem_banner.hide()

    def show_problem(self, path: str, message: str, focus: bool = True, banner: bool = True) -> None:
        """Opens at a problem: the banner says what is wrong, and the field
        at ``path`` (when there is one) is marked, and shown and focused
        when ``focus`` (not while the user types in the form: a live form
        in the Scenario Editor marks a problem where it is, U-01).
        ``banner`` False: the field only, while the user is still typing in
        it (audit 2026-12 VC-06); the banner keeps what it showed."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        message = self.problem_text(message)
        if banner:
            self.problem_banner.show_problem(message)
        widget = self.field_widget(path)
        if widget is None:
            return
        if not isinstance(widget, (QGroupBox, QPushButton)):
            show_field_error(widget, message)
            if focus:
                clear_on_edit(widget)
            self._problem_field = widget
        if focus:
            bring_into_view(widget)

    def _fsw_default_params(self, fsw_mode) -> dict:
        params = pointing_modes.template_params(fsw_mode)
        if "target_ground_station" in params and self._ground_station_names:
            params["target_ground_station"] = self._ground_station_names[0]
        return params

    def _build_fsw_form(self, fsw_mode, params: dict) -> None:
        specs = pointing_modes.MODE_PARAMS.get(fsw_mode, []) if fsw_mode is not None else []
        stations = list(self._ground_station_names)
        options = {
            "target_ground_station": (stations, not stations),
            "target_body": (pointing_modes.TARGET_BODIES, True),
        }
        empty = "This mode has no parameters." if fsw_mode is not None else "No attitude control selected."
        self.fsw_param_form.set_specs(specs, params, options=options, empty_text=empty)
        for widget in (self.fsw_params_legend, self.fsw_reset_template_button):  # nothing to tick or to put back
            widget.setHidden(not specs)
        station_box = self.fsw_param_form.include_box("target_ground_station")
        body_box = self.fsw_param_form.include_box("target_body")
        if station_box is not None and body_box is not None:
            # Exactly one target: ticking one unticks the other.
            station_box.toggled.connect(lambda on: on and body_box.setChecked(False))
            body_box.toggled.connect(lambda on: on and station_box.setChecked(False))

    def _on_fsw_mode_changed(self, _index: int) -> None:
        mode = self.fsw_mode_combo.currentData()
        self._fsw_mode_params[self._current_fsw_mode] = self.fsw_param_form.params()
        self._current_fsw_mode = mode
        self._build_fsw_form(mode, self._fsw_mode_params.get(mode, self._fsw_default_params(mode)))
        if mode == "attitudeTimeline":
            self.timeline_editor.ensure_entry()
        self._refresh_fsw_hint()

    def _refresh_fsw_hint(self, *_args) -> None:
        # Comms pointing runs its own guidance AND feeds 'Control gains'
        # into its mrpFeedback loop (engine.service) -- the plain "(none)"
        # hint ("...coasts...") was flatly wrong for a comms_pointing
        # spacecraft such as template 19's.
        mode = self.fsw_mode_combo.currentData()
        # Comms pointing is built with Communications, after Attitude: until then it is off, and it
        # refreshes this hint once it exists.
        comms_pointing = self.__dict__.get("comms_pointing_group")
        if self._attitude_page is not None:
            self._attitude_page.tell({"attitude by comms": comms_pointing is not None and comms_pointing.isChecked()})
            return
        comms = comms_pointing is not None and comms_pointing.isChecked() and mode is None
        self.fsw_params_group.setVisible(mode is not None and mode != "attitudeTimeline")
        # Shown in every mode, so the page keeps its layout; it edits only in its own mode (AT-1).
        set_off_reason(self.timeline_editor, mode == "attitudeTimeline",
                       "Off: set FSW mode to Attitude timeline to edit its entries.")
        if comms:
            self.fsw_hint_label.setText("Attitude is controlled by Comms pointing (Communications section); "
                                        "the control gains still apply.")
            return
        self.fsw_hint_label.setText(pointing_modes.hint_text(mode))

    def _on_fsw_reset_template(self) -> None:
        mode = self.fsw_mode_combo.currentData()
        self._build_fsw_form(mode, self._fsw_default_params(mode))

    def _on_cp_sun_axis_default_toggled(self, checked: bool) -> None:
        for box in (self.cp_sun_axis_x, self.cp_sun_axis_y, self.cp_sun_axis_z):
            set_off_reason(box, not checked, "Off: the solar-panel normal is the Sun axis. Untick Sun axis: use the "
                                             "solar-panel normal to give another axis.")

    def show_preset(self, record=None, status=None) -> None:
        """The preset this spacecraft was made from (``schema.scenario.
        PresetRecord``) and ``preset_status``; None hides the line."""
        if not hasattr(self, "preset_label"):
            return
        if record is None or status is None:
            self.preset_label.setVisible(False)
            self.preset_label.setToolTip("")
            return
        changed = status["changed"]
        self.preset_label.setText(f"From preset {record.preset}: {status['kept']} of {len(record.values)} values as "
                                  f"it gave them" + (f", {len(changed)} changed" if changed else ""))
        lines = [f"{path}: {value:g} in the preset, " + ("removed" if now is None else f"{now:g} now")
                 for path, value, now in changed]
        self.preset_label.setToolTip("\n".join(["Changed since the preset:", *lines]) if lines
                                     else "Every value as the preset gave it")
        self.preset_label.setVisible(True)

    def show_value_marks(self, marks: dict) -> None:
        """``{path within the spacecraft: (status, mark, value used, what it
        changes)}``: the notes of the marked fields (only the orbit's fields
        carry one)."""
        self.orbit_widget.show_value_marks({path[len("orbit."):]: shown for path, shown in marks.items()
                                            if path.startswith("orbit.")})

    def to_dataclass(self) -> SpacecraftConfig:
        name = self.name_edit.text().strip()
        if self._orbit_only:
            # Tabs/group are hidden above -- force-clear rather than trust
            # their (stale, possibly pre-populated-from-an-existing-config)
            # widget state, so this dialog can never itself produce a
            # config that violates Scenario.simulation_mode's "orbit_only"
            # rule (see that field's docstring), regardless of what was on
            # the spacecraft being edited before the scenario's mode was
            # switched to "orbit_only".
            fsw_mode, fsw_params, sensors, actuators, power, comms_pointing = None, {}, [], [], None, None
            attitude_timeline = []
        else:
            fsw_mode = self.fsw_mode_combo.currentData()
            fsw_params = self.fsw_param_form.params()
            missing = pointing_modes.missing_required_keys(fsw_mode, fsw_params)
            if missing:
                raise ValueError(
                    f"FSW mode {fsw_mode!r} is missing required params key(s): {', '.join(missing)} – "
                    "tick 'Point at ground station' or 'Point at celestial body'"
                    if fsw_mode == "locationPointing" else
                    f"FSW mode {fsw_mode!r} is missing required params key(s): {', '.join(missing)} – "
                    "use 'Reset to template' for a working example"
                )
            attitude_timeline = self.timeline_editor.entries() if fsw_mode == "attitudeTimeline" else []
            sensors = self.sensor_list.to_list()
            actuators = self.actuator_list.to_list()
            power = self._power_to_dataclass()
            comms_pointing = self._comms_pointing_to_dataclass()
        model = copy.deepcopy(self._model)
        if self._orbit_only and model is not None:
            model.release_arrays()  # an orbit-only spacecraft has no solar arrays for its joints to name
        config = SpacecraftConfig(
            name=name,
            orbit=self.orbit_widget.to_dataclass(),
            dry_mass_kg=self.dry_mass_kg.value(),
            inertia_kg_m2=self._inertia_from_form(),
            center_of_mass_b_m=[self.com_x.value(), self.com_y.value(), self.com_z.value()],
            model=model,
            sigma_bn_init=[self.sigma1.value(), self.sigma2.value(), self.sigma3.value()],
            omega_bn_b_init_rad_s=[file_value(box) for box in (self.omega1, self.omega2, self.omega3)],
            sensors=sensors,
            actuators=actuators,
            fsw_mode=fsw_mode,
            fsw_params=fsw_params,
            attitude_timeline=attitude_timeline,
            flight_software=self.controller_group.section() if fsw_mode is not None else None,
            control_params=self.control_param_form.params(),
            control_design=self.control_design_group.to_config(),
            power=power,
            comms_pointing=comms_pointing,
            rf_link=self._rf_link_to_dataclass(),
            data_handling=self._data_handling_to_dataclass(),
            station_keeping=self._station_keeping_to_dataclass(),
            geo_station_keeping=self._geo_station_keeping_to_dataclass(),
            libration_station_keeping=self._libration_station_keeping_to_dataclass(),
            phasing_keeping=self._phasing_keeping_to_dataclass(),
            roe_formation=self._roe_formation_to_dataclass(),
            optical_navigation=self._optical_navigation_to_dataclass(),
            landmark_navigation=self._landmark_navigation_to_dataclass(),
            constant_thrust=self._constant_thrust_to_dataclass(),
            momentum_dumping=self._momentum_dumping_to_dataclass(),
            magnetic_momentum_management=self._magnetic_momentum_management_to_dataclass(),
            detumble=None if self._orbit_only else self._detumble_to_dataclass(),
            navigation_error=None if self._orbit_only else self._navigation_error_to_dataclass(),
            fuel_tank=self._fuel_tank_to_dataclass(),
            propellant_budget=self.budget_group.to_config(),
            model_analyses=None if self._orbit_only else self.model_analyses_group.to_config(),
            thermal=None if self._orbit_only else self.thermal_group.to_config(),
            budgets=copy.deepcopy(self._budgets),
            **copy.deepcopy(self._other_pages),
            enable_drag=self.enable_drag_check.isChecked(),
            drag_coeff=self.drag_coeff.value(),
            drag_area_m2=self.drag_area_m2.value(),
            enable_srp=self.enable_srp_check.isChecked(),
            srp_coeff=self.srp_coeff.value(),
            srp_area_m2=self.srp_area_m2.value(),
            facets=[] if self._orbit_only else self.facet_table.to_list(),
            facet_shadowing=not self._orbit_only and self.facet_shadowing_check.isChecked(),
            earth_radiation_pressure=self.earth_radiation_pressure_check.isChecked(),
            solar_arrays=[] if self._orbit_only else self.solar_array_table.to_list(),
            slosh=[] if self._orbit_only else self.slosh_table.to_list(),
            hinged_segments=[] if self._orbit_only else self.hinged_segment_table.to_list(),
            sliding_segments=[] if self._orbit_only else self.sliding_segment_table.to_list(),
            enable_gravity_gradient=self.gravity_gradient_check.isChecked(),
        )
        config.validate()  # raises ScenarioValidationError with a specific message on anything bad
        return config

    # -- inertia and the 3D model -----------------------------------------------------------------------------

    def _show_default_gains(self) -> None:
        """The gains the engine applies when K or P is unticked: the
        reference gains scaled by this spacecraft's inertia
        (engine.control_gains), in the legend and in the unticked fields.
        Transparency audit 3.4: the form showed the unscaled 3.5 and 30.
        The fields show four significant figures, as the legend does
        (audit 2026-12 VC-11: 0.07388888888888889 cut off its unit); an
        unticked gain is not written, so the engine applies the exact one."""
        if self._tell_gains is not None:
            self._tell_gains()
            return
        inertia = self._inertia_from_form()
        self.control_legend.set_rows(units.display_rows(control_gains.default_gains_rows(inertia)))
        for key, value in control_gains.default_mrp_gains_for_inertia(inertia).items():
            box = self.control_param_form.include_box(key)
            if box is not None and not box.isChecked():
                self.control_param_form.set_value(key, float(f"{value:.4g}"), include=False)
        self._show_gain_response()

    def set_fsw_step_provider(self, provider) -> None:
        """Give the gains read-out the flight software step [s] (``provider()``,
        the scenario's integration time step); a section not built yet reads
        it when it is built (this builds none)."""
        self.fsw_step_provider = provider
        if "gain_response_table" in self.__dict__:
            self._show_gain_response()
        if "controller_group" in self.__dict__:
            self.controller_group.show_response()

    def _show_gain_response(self) -> None:
        """The natural frequency, damping, settling time and overshoot that
        the applied K and P give about each body axis (42 review I42-02),
        and a warning when the loop is too fast for the flight software
        step (``fsw_step_provider``, the scenario's integration time step)
        or barely damped."""
        if self._tell_gains is not None:
            self._tell_gains()
            return
        responses = control_gains.gain_response(self.control_param_form.params(), self._inertia_from_form())
        self.gain_response_table.set_rows(control_gains.response_rows(responses))
        self.gain_response_table.setVisible(bool(responses))
        step = self.fsw_step_provider() if self.fsw_step_provider is not None else None
        self.gain_response_notes.set_notes(control_gains.gain_warnings(responses, step))

    def _inertia_from_form(self) -> list:
        """The moments from the form; the products of inertia as loaded or
        as the 3D model gave them (the form does not edit them)."""
        i = list(self._full_inertia)
        i[0], i[4], i[8] = self.ixx.value(), self.iyy.value(), self.izz.value()
        return i

    def _show_products(self) -> None:
        i = self._full_inertia
        products = (i[1], i[2], i[5])
        if any(abs(v) > 0.0 for v in products):
            self.products_label.set_rows([(name, f"{value:.6g}", "kg·m²")
                                          for name, value in (("Ixy", i[1]), ("Ixz", i[2]), ("Iyz", i[5]))])
            self.products_label.setVisible(True)
        else:
            self.products_label.setVisible(False)

    def _base_dir(self):
        return self._base_dir_provider() if self._base_dir_provider else None

    def _build_model_tab(self, tab: QWidget) -> None:
        layout = QVBoxLayout(tab)
        intro = QLabel("Build the spacecraft from shapes or an .obj file: it gives the mass, center of mass, "
                       "inertia and facets, and the 3D views show it.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.model_summary = ModelSummary()
        layout.addWidget(self.model_summary)
        self.open_model_button = QPushButton("Open 3D model editor...")
        self.open_model_button.clicked.connect(self._on_open_model_editor)
        self.apply_model_button = QPushButton("Apply the model")
        self.apply_model_button.setToolTip("Write the model's mass properties and facets into this spacecraft.")
        self.apply_model_button.clicked.connect(self._on_apply_model)
        self.remove_model_button = QPushButton("Remove the model")
        self.remove_model_button.setToolTip("Keeps the values it gave; they become editable again.")
        self.remove_model_button.clicked.connect(self._on_remove_model)
        self.choose_satellite_button = QPushButton("Choose another satellite...")
        self.choose_satellite_button.setToolTip("Swap this satellite for one of the gallery. It shows what changes "
                                                "first, and Undo takes it back.")
        self.choose_satellite_button.clicked.connect(self.satellite_requested)
        self.save_satellite_button = QPushButton("Save to gallery...")
        self.save_satellite_button.setToolTip("Save this satellite with everything on board, to use it in other "
                                              "scenarios too.")
        self.save_satellite_button.clicked.connect(self.satellite_save_requested)
        if not self._embedded:  # a dialog's own edits are not in the scenario yet
            for button in (self.choose_satellite_button, self.save_satellite_button):
                button.hide()  # never shown here: without a parent it would be a window
        layout.addWidget(flow_row(self.open_model_button, self.choose_satellite_button, self.save_satellite_button,
                                  self.apply_model_button, self.remove_model_button))  # too many for one line on a narrow page
        from .model_analyses_editor import ModelAnalysesGroup

        config = self._init_config
        self.model_analyses_group = ModelAnalysesGroup(config.model_analyses if config else None)
        layout.addWidget(self.model_analyses_group)
        layout.addStretch(1)
        self._refresh_model_tab()

    def _build_thermal_section(self, tab: QWidget) -> None:
        """The Thermal model section (thermal review TH-02, TH-03): the
        thermal model's editor; in orbit-only mode, why it is off and the
        action that turns the attitude on."""
        layout = QVBoxLayout(tab)
        # Orbit only simulates no attitude, and the thermal cases are solved on the run's attitude: the group
        # is off and hidden there (_ORBIT_ONLY_GROUPS), so the section says why and offers the way out (TH-03).
        self.thermal_needs_attitude = EmptyState(
            "Thermal needs the attitude",
            "The thermal model is solved on the run's attitude, which Orbit only does not simulate. Switch the "
            "scenario's simulation mode to Full attitude to add or edit the thermal model.",
            action=SWITCH_TO_ATTITUDE if self._embedded else None, compact=True)
        self.thermal_needs_attitude.button.setToolTip(
            "Set Scenario › General › Simulation mode to Full attitude (Undo brings Orbit only back).")
        self.thermal_needs_attitude.button.clicked.connect(self.attitude_mode_requested)
        layout.addWidget(self.thermal_needs_attitude)  # parent it first: shown parentless it would be a window
        self.thermal_needs_attitude.setVisible(self._orbit_only)
        from .thermal_editor import ThermalGroup

        config = self._init_config
        self.thermal_group = ThermalGroup(config.thermal if config else None, self._thermal_target, self._base_dir)
        self.thermal_group.model_changed.connect(self.model_edited)  # the material library linked (R10)
        layout.addWidget(self.thermal_group)
        layout.addStretch(1)

    def _thermal_target(self) -> SimpleNamespace:
        """What the thermal model reads of this spacecraft: its name, its
        3D model and its flexible solar arrays (each a node of its own, so
        the editor shows their capacitance)."""
        try:
            arrays = [] if self._orbit_only else self.solar_array_table.to_list()
        except ValueError:  # a cell that does not read: the arrays' own section says so
            arrays = []
        return SimpleNamespace(name=self.name_edit.text().strip(), model=self._model, solar_arrays=arrays)

    def _model_target(self):
        """What model3d.applied_values needs of this spacecraft: its model
        and what moves on the body (its mass is added to the dry mass)."""
        tables = {"solar_arrays": self.solar_array_table, "hinged_segments": self.hinged_segment_table,
                  "sliding_segments": self.sliding_segment_table}
        moving = {name: [] if self._orbit_only else table.to_list() for name, table in tables.items()}
        return SimpleNamespace(model=self._model, **moving)

    def _refresh_model_tab(self) -> None:
        from ..model3d import model as model3d

        has_model = self._model is not None
        self.apply_model_button.setVisible(has_model)
        self.remove_model_button.setVisible(has_model)
        self.open_model_button.setText("Open 3D model editor..." if has_model else "Build a 3D model...")
        if not has_model:
            self.model_summary.show_text("No 3D model: mass, inertia and facets are typed in.")
            self._update_model_locks()
            return
        derived = model3d.derive(self._model, self._base_dir())
        rows = [("Parts", f"{len(self._model.parts)}", "")]
        note = _parts_note([p.name for p in self._model.parts])
        if derived.mass_properties is not None:
            props = model3d.tidy(derived.mass_properties)
            com = props.center_of_mass_m
            rows += [("Mass", f"{props.mass_kg:.6g}", "kg"), ("Centre of mass x", f"{com[0]:.4g}", "m"),
                     ("Centre of mass y", f"{com[1]:.4g}", "m"), ("Centre of mass z", f"{com[2]:.4g}", "m")]
            note += f". Mass properties: {self._model.mass_properties_source}."
        if derived.faces:
            rows.append(("Facets", f"{len(derived.faces)}", ""))
        current = SimpleNamespace(**self._model_target().__dict__, dry_mass_kg=self.dry_mass_kg.value(),
                                  center_of_mass_b_m=[self.com_x.value(), self.com_y.value(), self.com_z.value()],
                                  inertia_kg_m2=self._inertia_from_form(),
                                  facets=[] if self._orbit_only else self.facet_table.to_list())
        stale = model3d.stale_fields(current, derived, orbit_only=self._orbit_only)
        state = (f"Out of date: {', '.join(stale)}. Click Apply the model." if stale else
                 "This spacecraft's values match the model.")
        self.model_summary.show_model(rows, note, derived.errors + derived.warnings, state, bool(stale))
        self._update_model_locks()

    def _update_model_locks(self) -> None:
        """Fields the model fills are shown but not editable while it does."""
        mass_locked = self._model is not None and self._model.apply_mass_properties
        facets_locked = self._model is not None and self._model.apply_facets and not self._orbit_only
        # Off with the reason and what turns it on, in the tooltip (UI audit UI-42).
        mass_tip = ("Off: the 3D model gives this value (3D model tab). To type it here, untick 'Apply the mass "
                    "properties to the spacecraft' in the 3D model editor, or remove the model.")
        for box in (self.dry_mass_kg, self.com_x, self.com_y, self.com_z, self.ixx, self.iyy, self.izz):
            set_off_reason(box, not mass_locked, mass_tip)
            box.setStatusTip(mass_tip if mass_locked else "")
        set_off_reason(self.facet_table, not facets_locked,
                       "Off: the 3D model gives the facets (3D model tab). To edit them here, untick 'Apply the "
                       "facets' in the 3D model editor, or remove the model.")

    def _on_orbit_imported(self, path: str, file_format: str) -> None:
        """An orbit read from a CCSDS OPM or OMM: its import record (the
        file's path and SHA-256, the values read), sent now from a page's
        form, on OK from a dialog."""
        from .. import ccsds_files, history

        name = self.name_edit.text().strip() or "sat-1"
        try:
            record = ccsds_files.orbit_import_record(name, self.orbit_widget.to_dataclass(), path, file_format,
                                                     history.current_author())
        except OSError as exc:  # the file went between reading and hashing
            report(self, f"The orbit was set, but its source could not be recorded: {exc.strerror or exc}",
                   kind="warning")
            return
        self.pending_orbit_import = record
        if self._embedded:
            self.import_recorded.emit(record)

    def pending_imports(self) -> list:
        """The import records made in this dialog (a 3D model, an orbit),
        under the spacecraft's name now."""
        name = self.name_edit.text().strip()
        records = [r for r in (self.pending_import, self.pending_orbit_import, self.pending_devices_import,
                               self.pending_power_import) if r is not None]
        for record in records:
            if name:
                record.spacecraft = name
        return records

    def _devices(self) -> SimpleNamespace:
        """The devices as the form holds them (the 3D model editor edits
        their mounts); the comms pointing only when its form reads."""
        try:
            comms_pointing = None if self._orbit_only else self._comms_pointing_to_dataclass()
        except ValueError:
            comms_pointing = None
        try:  # the Joints tab takes a hinge line from one (slice S13)
            arrays = [] if self._orbit_only else self.solar_array_table.to_list()
        except ValueError:
            arrays = []
        return SimpleNamespace(sensors=[] if self._orbit_only else self.sensor_list.to_list(),
                               actuators=[] if self._orbit_only else self.actuator_list.to_list(),
                               rf_link=self._rf_link_to_dataclass(), comms_pointing=comms_pointing,
                               solar_arrays=arrays)

    def _on_open_model_editor(self) -> None:
        """The 3D model editor, as a window of its own (not modal: OK applies
        its model and mounts here when it is clicked)."""
        from .model_editor_dialog import ModelEditorDialog

        if self.model_editor_opener is not None:
            self.model_editor_opener()
            return
        if self._model_editor is not None:
            self._model_editor.show_window()
            return
        name = self.name_edit.text().strip() or "sat-1"
        editor = ModelEditorDialog(self._model, spacecraft_name=name,
                                   base_dir=self._base_dir_provider, parent=self,
                                   simulation_mode="orbit_only" if self._orbit_only else "full_attitude",
                                   devices=self._devices(), previous_import=self.pending_import or _model_import(
                                       self._imports_provider, name))
        editor.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        editor.accepted.connect(lambda editor=editor: self._apply_model_editor(editor))
        editor.finished.connect(lambda _result: setattr(self, "_model_editor", None))
        self._model_editor = editor
        editor.show_window()

    def _apply_model_editor(self, editor) -> None:
        """The 3D model editor's OK: its model and mounts into the form."""
        self._model = editor.model()
        if editor.import_record() is not None:
            self.pending_import = editor.import_record()
            if self._embedded:
                self.import_recorded.emit(self.pending_import)
        shift = getattr(editor, "origin_shift", lambda: None)()
        if shift:
            self._move_origin(shift)
        devices = editor.devices()
        if not self._orbit_only:
            self.sensor_list.set_mounts({d.name: d.mount for d in devices.sensors})
            self.actuator_list.set_mounts({d.name: d.mount for d in devices.actuators})
        if devices.rf_link is not None:
            self._rf_antenna_mount = devices.rf_link.antenna_mount
        if editor.device_import() is not None and not self._orbit_only:
            self._add_imported_devices(*editor.device_import())
        if editor.power_import() is not None and not self._orbit_only:
            self._set_imported_power(*editor.power_import())
        self._on_apply_model()

    def _move_origin(self, shift) -> None:
        """An IDM-CIC import in the 3D model editor moved the origin of the
        body frame by ``shift`` [m]: every other position on the form moves
        with it (``model3d.origin.move_spacecraft_origin``), and so do the
        positions in the devices' import record."""
        from ..model3d.origin import move_spacecraft_origin, shift_record_values

        try:
            config = self.to_dataclass()
        except (ValueError, ScenarioValidationError) as exc:
            report(self, "The IDM-CIC import moved the origin of the body frame by "
                         f"[{', '.join(f'{v:.6g}' for v in shift)}] m, but the form does not read ({exc}): the "
                         "positions on its other pages are still measured from the old origin.", kind="warning")
            return
        move_spacecraft_origin(config, shift)
        if not self._orbit_only:
            self.sensor_list.from_list(config.sensors)
            self.actuator_list.from_list(config.actuators)
            self.facet_table.from_list(config.facets)
            self.solar_array_table.from_list(config.solar_arrays)
            self.slosh_table.from_list(config.slosh)
            self.hinged_segment_table.from_list(config.hinged_segments)
            self.sliding_segment_table.from_list(config.sliding_segments)
        if config.fuel_tank is not None:
            for box, value in zip((self.ft_tank_pos_x, self.ft_tank_pos_y, self.ft_tank_pos_z),
                                  config.fuel_tank.tank_position_b_m, strict=True):
                box.setValue(value)
        if config.rf_link is not None:
            self._rf_antenna_mount = config.rf_link.antenna_mount
        previous = self.pending_devices_import or _devices_import(self._imports_provider, config.name)
        if previous is not None:
            self.pending_devices_import = dataclasses.replace(previous,
                                                              values=shift_record_values(previous.values, shift))
            if self._embedded:
                self.import_recorded.emit(self.pending_devices_import)

    def _set_imported_power(self, plan, choice) -> None:
        """The power budget values an IDM-CIC import chose, into the Power
        page (``idm_import.apply_power``), with their record."""
        from .. import history, idm_import

        try:
            config = self.to_dataclass()
        except (ValueError, ScenarioValidationError) as exc:
            report(self, f"The power budget values from the IDM-CIC model were not set: the form does not read "
                         f"({exc}).")
            return
        previous = self.pending_power_import or _target_import(self._imports_provider, config.name, "power")
        shim = SimpleNamespace(spacecraft=[config], imports=[previous] if previous is not None else [])
        summary = SimpleNamespace(power_set=[])
        try:
            values = idm_import.apply_power(shim, config.name, plan, choice, history.current_author(), summary)
        except idm_import.IdmError as exc:
            report(self, f"The power budget values from the IDM-CIC model were not set: {exc}.")
            return
        if values:
            power = config.power
            self.power_group.setChecked(True)
            self.panel_area_m2.setValue(power.panel_area_m2)
            self.panel_efficiency.setValue(power.panel_efficiency)
            for spin, value in zip((self.panel_normal_x, self.panel_normal_y, self.panel_normal_z),
                                   power.panel_normal_b):
                spin.setValue(value)
            self.bus_idle_power_w.setValue(power.bus_idle_power_w)
            self.battery_capacity_wh.setValue(power.battery_capacity_wh)
            self.battery_initial_soc.setValue(power.battery_initial_soc)
            self.pending_power_import = shim.imports[-1]
            if self._embedded:
                self.import_recorded.emit(self.pending_power_import)
        report(self, power_import_message(summary.power_set), kind="info" if values else "warning")

    def _add_imported_devices(self, plan, choices) -> None:
        """The devices an IDM-CIC import found and the user chose, into the
        Sensors and Actuators lists and the thrusters into the 3D model's
        equipment (``idm_import.add_devices``, which leaves out what the
        spacecraft cannot take), with their record."""
        from .. import history, idm_import

        try:
            config = self.to_dataclass()
        except (ValueError, ScenarioValidationError) as exc:
            report(self, f"The devices found in the IDM-CIC model were not added: the form does not read ({exc}).")
            return
        previous = self.pending_devices_import or _devices_import(self._imports_provider, config.name)
        shim = SimpleNamespace(spacecraft=[config], imports=[previous] if previous is not None else [])
        result = idm_import.add_devices(shim, config.name, plan, choices, history.current_author())
        self.sensor_list.add_items(result.sensors)
        self.actuator_list.add_items(result.actuators)
        if result.equipment:  # the thrusters, on the 3D model (decision IDM-32)
            self._model = config.model
        if result.values:
            self.pending_devices_import = shim.imports[-1]
            if self._embedded:
                self.import_recorded.emit(self.pending_devices_import)
        added = result.sensors or result.actuators or result.equipment
        report(self, device_import_message(result), kind="info" if added else "warning")

    def done(self, result: int) -> None:
        """A dialog does not close under its open 3D model editor: the
        editor's OK or Cancel comes first, so its edits are not lost."""
        if self._model_editor is not None and self._model_editor.isVisible():
            self._model_editor.show_window()
            report(self, "The 3D model editor of this spacecraft is still open: click OK in it to apply its "
                         "changes, or Cancel, first.", kind="warning")
            return
        super().done(result)

    def _on_apply_model(self) -> None:
        from ..model3d import model as model3d

        if self._model is None:
            return
        derived = model3d.derive(self._model, self._base_dir())
        values = model3d.applied_values(self._model_target(), derived, orbit_only=self._orbit_only)
        if "dry_mass_kg" in values:
            self.dry_mass_kg.setValue(values["dry_mass_kg"])
            for box, value in zip((self.com_x, self.com_y, self.com_z), values["center_of_mass_b_m"]):
                box.setValue(value)
            self._full_inertia = list(values["inertia_kg_m2"])
            self.ixx.setValue(self._full_inertia[0])
            self.iyy.setValue(self._full_inertia[4])
            self.izz.setValue(self._full_inertia[8])
            self._show_products()
        if "facets" in values:
            self.facet_table.from_list(values["facets"])
        self._refresh_model_tab()

    def _on_remove_model(self) -> None:
        self._model = None
        self._refresh_model_tab()
        self.model_edited.emit()

    def _comms_pointing_to_dataclass(self) -> CommsPointingConfig | None:
        if not self.comms_pointing_group.isChecked():
            return None
        target_ground_station = self.cp_ground_station_combo.currentData()
        if target_ground_station is None:
            raise ScenarioValidationError(
                "comms_pointing is enabled but no ground station is selectable – add a ground "
                "station to this scenario first, or uncheck 'Comms pointing'"
            )
        sun_pointing_axis_b = None if self.cp_sun_axis_default_check.isChecked() else [
            self.cp_sun_axis_x.value(), self.cp_sun_axis_y.value(), self.cp_sun_axis_z.value(),
        ]
        return CommsPointingConfig(
            target_ground_station=target_ground_station,
            antenna_boresight_b=[self.cp_boresight_x.value(), self.cp_boresight_y.value(), self.cp_boresight_z.value()],
            sun_pointing_axis_b=sun_pointing_axis_b,
            comms_power_w=self.cp_comms_power_w.value(),
        )

    def _station_keeping_to_dataclass(self) -> StationKeepingConfig | None:
        if not self.station_keeping_group.isChecked():
            return None
        return StationKeepingConfig(
            target_altitude_km=self.sk_target_altitude_km.value(),
            deadband_km=self.sk_deadband_km.value(),
            thrust_n=self.sk_thrust_n.value(),
            isp_s=self.sk_isp_s.value(),
            propellant_kg=self.sk_propellant_kg.value(),
            eclipse_sunlit_threshold=self.sk_eclipse_sunlit_threshold.value(),
            min_on_time_s=self.sk_min_on_time_s.value(),
            eccentricity_neutral_burns=self.sk_eccentricity_neutral_check.isChecked(),
        )

    def _geo_station_keeping_to_dataclass(self) -> GeoStationKeepingConfig | None:
        if not self.geo_station_keeping_group.isChecked():
            return None
        return GeoStationKeepingConfig(
            target_longitude_deg=self.geo_longitude_deg.value(),
            longitude_deadband_deg=self.geo_deadband_deg.value(),
            inclination_max_deg=self.geo_inclination_max_deg.value(),
            thrust_n=self.geo_thrust_n.value(),
            isp_s=self.geo_isp_s.value(),
            propellant_kg=self.geo_propellant_kg.value(),
        )

    def _libration_station_keeping_to_dataclass(self) -> LibrationStationKeepingConfig | None:
        if not self.libration_station_keeping_group.isChecked():
            return None
        interval = self.lsk_interval_days.value()
        return LibrationStationKeepingConfig(
            thrust_n=self.lsk_thrust_n.value(),
            isp_s=self.lsk_isp_s.value(),
            propellant_kg=self.lsk_propellant_kg.value(),
            min_delta_v_m_s=self.lsk_min_delta_v_m_s.value(),
            maneuver_interval_days=interval if interval > 0.0 else None,
        )

    def _constant_thrust_to_dataclass(self) -> ConstantThrustConfig | None:
        if not self.constant_thrust_group.isChecked():
            return None
        return ConstantThrustConfig(
            frame=self.ct_frame_combo.currentText(),
            direction=[self.ct_dir_x.value(), self.ct_dir_y.value(), self.ct_dir_z.value()],
            thrust_n=self.ct_thrust_n.value(),
            isp_s=self.ct_isp_s.value(),
            propellant_kg=self.ct_propellant_kg.value(),
        )

    def _momentum_dumping_to_dataclass(self) -> MomentumDumpingConfig | None:
        if not self.momentum_dumping_group.isChecked():
            return None
        return MomentumDumpingConfig(
            hs_max=self.md_hs_max.value(),
            thr_min_fire_time=self.md_thr_min_fire_time.value(),
            max_counter_value=int(self.md_max_counter_value.value()),
        )

    # (channel, row label, unit, spin-box maximum)
    _NAV_ROWS = (("attitude", "Attitude", "deg", 90.0), ("rate", "Body rate", "deg/s", 10.0),
                 ("sun", "Sun heading", "deg", 90.0), ("position", "Position", "m", 1.0e5),
                 ("velocity", "Velocity", "m/s", 1.0e2))

    def _build_navigation_error_group(self, nav0) -> None:
        """Navigation error: per channel, the random-walk step and its bound
        (NavigationErrorConfig), and the seed."""
        self.navigation_error_group = QGroupBox("Navigation error (what the flight software is told)")
        self.navigation_error_group.setCheckable(True)
        self.navigation_error_group.setChecked(nav0 is not None)
        self.navigation_error_group.setToolTip(
            "Off: the flight software sees the true state. On: Basilisk's navigation model adds a "
            "random walk to each value, held within its bound. Plots then show the true attitude, and "
            "the navigation errors separately.")
        grid = QGridLayout(self.navigation_error_group)
        header_step, header_bound = QLabel("Step per update (1-sigma)"), QLabel("Bound")
        for label in (header_step, header_bound):
            set_role(label, tone="secondary")
        grid.addWidget(header_step, 0, 1)
        grid.addWidget(header_bound, 0, 2)
        self.nav_spins = {}
        for row, (channel, label, unit, maximum) in enumerate(self._NAV_ROWS, start=1):
            step, bound = nav0.channel(channel) if nav0 is not None else (0.0, 0.0)
            spins = (_spin(0.0, maximum, decimals=6, step=0.001, value=step),
                     _spin(0.0, maximum, decimals=6, step=0.01, value=bound))
            for spin, part in zip(spins, ("step per update", "bound")):
                spin.setSuffix(units.suffix(unit))
                spin.setAccessibleName(f"{label} {part}")  # a grid row has no form label
            grid.addWidget(QLabel(label), row, 0)
            grid.addWidget(spins[0], row, 1)
            grid.addWidget(spins[1], row, 2)
            self.nav_spins[channel] = spins
        self.nav_seed = SpinBox()
        self.nav_seed.setRange(-1, 2 ** 31 - 1)
        self.nav_seed.setSpecialValueText("Basilisk default")
        self.nav_seed.setValue(nav0.seed if nav0 is not None and nav0.seed is not None else -1)
        self.nav_seed.setToolTip("The same seed gives the same errors in every run.")
        self.nav_seed.setAccessibleName("Random seed")
        grid.addWidget(QLabel("Random seed"), len(self._NAV_ROWS) + 1, 0)
        grid.addWidget(self.nav_seed, len(self._NAV_ROWS) + 1, 1)
        # Star tracker blinding in the loop (schema 18, 42 review I42-08, engine.blinded_navigation).
        self.nav_blinded_drift = _spin(0.0, 3600.0, decimals=3, step=0.1,
                                       value=nav0.blinded_drift_deg_h if nav0 is not None else 0.0)
        self.nav_blinded_drift.setSuffix(units.suffix("deg/h"))
        self.nav_blinded_drift.setSpecialValueText("Off")
        self.nav_blinded_drift.setToolTip(
            "While every star tracker with exclusion angles is blinded, the attitude the flight software "
            "reads turns away from the truth at this rate (the gyros' drift); it is corrected when a tracker "
            "sees stars again. Off (0): blinding does not change the navigation.")
        self.nav_blinded_drift.setAccessibleName("Drift while blinded")
        grid.addWidget(QLabel("Drift while blinded"), len(self._NAV_ROWS) + 2, 0)
        grid.addWidget(self.nav_blinded_drift, len(self._NAV_ROWS) + 2, 1)

    def _navigation_error_to_dataclass(self) -> NavigationErrorConfig | None:
        if not self.navigation_error_group.isChecked():
            return None
        values = {}
        for channel, _, unit, _ in self._NAV_ROWS:
            step, bound = self.nav_spins[channel]
            suffix = unit.replace("/", "_")
            values[f"{channel}_step_{suffix}"] = step.value()
            values[f"{channel}_bound_{suffix}"] = bound.value()
        seed = self.nav_seed.value()
        return NavigationErrorConfig(seed=None if seed < 0 else seed, blinded_drift_deg_h=self.nav_blinded_drift.value(),
                                     **values)

    def _detumble_to_dataclass(self) -> DetumbleConfig | None:
        if not self.detumble_group.isChecked():
            return None
        gain = self.det_gain_n_m_s.value()
        return DetumbleConfig(until_rate_deg_s=self.det_until_rate_deg_s.value(), hold_s=self.det_hold_s.value(),
                              gain_n_m_s=gain if gain > 0.0 else None)

    def _magnetic_momentum_management_to_dataclass(self) -> MagneticMomentumManagementConfig | None:
        if not self.magnetic_momentum_management_group.isChecked():
            return None
        wheel_speed_biases_rad_s = self.mmm_wheel_speed_biases.values()
        if not wheel_speed_biases_rad_s:
            raise ScenarioValidationError(
                "Magnetic momentum management needs at least one reaction wheel – add one in the "
                "Sensors and actuators section"
            )
        return MagneticMomentumManagementConfig(
            wheel_speed_biases_rad_s=wheel_speed_biases_rad_s,
            c_gain=self.mmm_c_gain.value(),
        )

    def _refresh_wheel_bias_rows(self) -> None:
        """One bias row per reaction wheel, in actuator-list order (the
        order the engine matches biases by); values follow position."""
        wheels = [a.name for a in self.actuator_list.to_list() if a.kind == "reaction_wheel"]
        current = self.mmm_wheel_speed_biases.values() or self._mmm_initial_biases
        self.mmm_wheel_speed_biases.set_rows(wheels, current)

    def _fuel_tank_to_dataclass(self) -> FuelTankConfig | None:
        if not self.fuel_tank_group.isChecked():
            return None
        return FuelTankConfig(
            propellant_mass_kg=self.ft_propellant_mass.value(),
            max_propellant_mass_kg=self.ft_max_propellant_mass.value(),
            tank_position_b_m=[self.ft_tank_pos_x.value(), self.ft_tank_pos_y.value(), self.ft_tank_pos_z.value()],
        )

    def _show_phasing_law_fields(self) -> None:
        """Only the chosen control law's own settings are shown."""
        law = self.pk_control_law_combo.currentData()
        drift = (self.pk_tolerance_fraction, self.pk_restore_tolerance_fraction, self.pk_correction_window_days,
                 self.pk_max_drift_days, self.pk_max_delta_sma_km)
        rows = [(w, law == "drift_orbit") for w in drift] + [
            (self.pk_mean_oe_gain, law == "mean_oe"),
            (self.pk_hill_position_gain, law == "hill_pd"), (self.pk_hill_velocity_gain, law == "hill_pd")]
        for widget, shown in rows:
            widget.setVisible(shown)
            label = self._pk_form.labelForField(widget)
            if label is not None:
                label.setVisible(shown)

    def _phasing_keeping_to_dataclass(self) -> PhasingKeepingConfig | None:
        if not self.phasing_keeping_group.isChecked():
            return None
        chief = self.pk_chief_combo.currentData()
        if chief is None:
            raise ScenarioValidationError(
                "phasing_keeping is enabled but no chief spacecraft is selectable – add another "
                "spacecraft to this scenario first, or uncheck 'Phasing keeping'"
            )
        target_separation_km = self.pk_target_separations.values()
        return PhasingKeepingConfig(
            chief_spacecraft=chief,
            target_separation_km=target_separation_km,
            reconfiguration_interval_days=self.pk_reconfiguration_interval_days.value(),
            tolerance_fraction=self.pk_tolerance_fraction.value(),
            restore_tolerance_fraction=self.pk_restore_tolerance_fraction.value(),
            correction_window_days=self.pk_correction_window_days.value(),
            max_drift_days=self.pk_max_drift_days.value(),
            max_delta_semi_major_axis_km=self.pk_max_delta_sma_km.value(),
            control_law=self.pk_control_law_combo.currentData(),
            mean_oe_gain=self.pk_mean_oe_gain.value(),
            hill_position_gain=self.pk_hill_position_gain.value(),
            hill_velocity_gain=self.pk_hill_velocity_gain.value(),
        )

    def _build_optical_navigation_group(self, on0: OpticalNavigationConfig | None, layout) -> None:
        """schema.scenario.OpticalNavigationConfig: the camera, its noise
        and the navigation filter's start."""
        defaults = on0 or OpticalNavigationConfig()
        self.optical_navigation_group = QGroupBox("Optical navigation (camera on the central body)")
        self.optical_navigation_group.setCheckable(True)
        self.optical_navigation_group.setToolTip(
            "Checking this ON gives the spacecraft a camera that sees the central body's disk. Each image's "
            "disk position and size give a position relative to the body (Basilisk's pixelLineConverter), "
            "and a Kalman filter (Basilisk's relativeODuKF) estimates position and velocity from them. The "
            "images are computed from the true geometry with pixel noise, not rendered. Needs Earth, the Mars "
            "barycentre or the Jupiter barycentre as the central body and the Sun in the run. In an orbit-only "
            "run the camera points at the body perfectly; with attitude, point the camera with "
            "'locationPointing' at the central body.")
        self.optical_navigation_group.setChecked(on0 is not None)
        form = QFormLayout(self.optical_navigation_group)
        self._on_form = form
        self.on_field_of_view_deg = _spin(0.1, 179.0, decimals=2, step=1.0, value=defaults.field_of_view_deg)
        self.on_field_of_view_deg.setToolTip("Edge to edge along the image's height (Basilisk's convention).")
        form.addRow("Field of view [deg]", self.on_field_of_view_deg)
        self.on_resolution_px = QWidget()
        row = QHBoxLayout(self.on_resolution_px)
        row.setContentsMargins(0, 0, 0, 0)
        self.on_resolution_spins = []
        for label, value in zip(("width", "height"), defaults.resolution_px):
            spin = SpinBox()
            spin.setRange(16, 16384)
            spin.setValue(int(value))
            spin.setSuffix(" px")
            spin.setAccessibleName(f"Resolution {label}")
            row.addWidget(spin)
            self.on_resolution_spins.append(spin)
        row.addStretch(1)
        form.addRow("Resolution [px] (width, height)", self.on_resolution_px)
        self.on_camera_mrp_cb = QWidget()
        row = QHBoxLayout(self.on_camera_mrp_cb)
        row.setContentsMargins(0, 0, 0, 0)
        self.on_camera_mrp_spins = []
        for axis, value in zip("123", defaults.camera_mrp_cb):
            spin = _spin(-1.0, 1.0, decimals=4, step=0.05, value=float(value))
            spin.setPrefix(f"σ{axis} ")
            spin.setAccessibleName(f"Camera mounting MRP {axis}")
            row.addWidget(spin)
            self.on_camera_mrp_spins.append(spin)
        row.addStretch(1)
        self.on_camera_mrp_cb.setToolTip(
            "The camera frame's orientation in the body frame as an MRP; the camera looks along its own +z. "
            "All zero: the camera looks along the body's +z axis.")
        form.addRow("Camera mounting [-] (MRP, camera from body)", self.on_camera_mrp_cb)
        rows = [
            ("measurement_interval_s", "Image every [s]", 1.0, 1.0e5, 1, 10.0,
             "One image, and one filter update, this often."),
            ("center_noise_px", "Disk centre noise [px] (1 sigma)", 0.0, 100.0, 3, 0.1,
             "Noise on where the disk's centre is found, each axis."),
            ("radius_noise_px", "Disk radius noise [px] (1 sigma)", 0.0, 100.0, 3, 0.1,
             "Noise on the disk's radius; it sets the range error, the largest part."),
            ("min_radius_px", "Smallest usable disk [px] (radius)", 0.1, 1.0e4, 2, 1.0,
             "A disk smaller than this, far away, is not used."),
            ("max_phase_angle_deg", "Largest phase angle [deg]", 0.1, 180.0, 1, 5.0,
             "Sun-body-camera angle above which the image is not used: 90° leaves out the night side."),
            ("initial_position_sigma_m", "Initial position uncertainty [m] (1 sigma)", 1.0e-3, 1.0e9, 3, 100.0,
             "The filter starts this far off (one random draw) and with this uncertainty, each axis."),
            ("initial_velocity_sigma_mps", "Initial velocity uncertainty [m/s] (1 sigma)", 1.0e-6, 1.0e4, 4, 0.1,
             "As above, for velocity."),
            ("process_noise_position_m", "Process noise, position [m] (1 sigma)", 0.0, 1.0e6, 4, 0.1,
             "What the filter adds to its uncertainty at each of its updates (Basilisk's relativeODuKF "
             "makes two per image)."),
            ("process_noise_velocity_mps", "Process noise, velocity [m/s] (1 sigma)", 0.0, 1.0e3, 6, 1.0e-4,
             "As above, for velocity."),
        ]
        for field_name, label, low, high, decimals, step, tip in rows:
            spin = _spin(low, high, decimals=decimals, step=step, value=float(getattr(defaults, field_name)))
            spin.setToolTip(tip)
            setattr(self, f"on_{field_name}", spin)
            form.addRow(label, spin)
        self.on_seed = SpinBox()
        self.on_seed.setRange(0, 2 ** 31 - 1)
        self.on_seed.setValue(int(defaults.seed))
        self.on_seed.setToolTip("The same seed gives the same pixel noise and starting error in every run.")
        form.addRow("Random seed", self.on_seed)
        layout.addWidget(self.optical_navigation_group)

    def _optical_navigation_to_dataclass(self) -> OpticalNavigationConfig | None:
        if not self.optical_navigation_group.isChecked():
            return None
        return OpticalNavigationConfig(
            field_of_view_deg=self.on_field_of_view_deg.value(),
            resolution_px=[spin.value() for spin in self.on_resolution_spins],
            camera_mrp_cb=[spin.value() for spin in self.on_camera_mrp_spins],
            measurement_interval_s=self.on_measurement_interval_s.value(),
            center_noise_px=self.on_center_noise_px.value(),
            radius_noise_px=self.on_radius_noise_px.value(),
            min_radius_px=self.on_min_radius_px.value(),
            max_phase_angle_deg=self.on_max_phase_angle_deg.value(),
            initial_position_sigma_m=self.on_initial_position_sigma_m.value(),
            initial_velocity_sigma_mps=self.on_initial_velocity_sigma_mps.value(),
            process_noise_position_m=self.on_process_noise_position_m.value(),
            process_noise_velocity_mps=self.on_process_noise_velocity_mps.value(),
            seed=self.on_seed.value(),
        )

    def _build_landmark_navigation_group(self, ln0: LandmarkNavigationConfig | None, layout) -> None:
        """schema.scenario.LandmarkNavigationConfig: landmarks, the camera
        and the navigation filter's start."""
        defaults = ln0 or LandmarkNavigationConfig()
        self.landmark_navigation_group = QGroupBox("Landmark navigation (camera on a small body's surface)")
        self.landmark_navigation_group.setCheckable(True)
        self.landmark_navigation_group.setToolTip(
            "Checking this ON places landmarks on the small body's shape model and gives the spacecraft a "
            "camera that sees them (Basilisk's pinholeCamera: whole pixels, only lit landmarks that face the "
            "camera; it does not check whether other terrain hides one). A Kalman filter (the tool's own) "
            "estimates position and velocity from the pixels, predicting with the shape's gravity. Needs 433 "
            "Eros with 'Gravity from the shape model' and the Sun in the run. In an orbit-only run the camera "
            "points at the body's centre; with attitude, point the camera with 'locationPointing' at the "
            "central body.")
        self.landmark_navigation_group.setChecked(ln0 is not None)
        form = QFormLayout(self.landmark_navigation_group)
        self._ln_form = form
        self.ln_landmark_count = SpinBox()
        self.ln_landmark_count.setRange(1, 1000)
        self.ln_landmark_count.setValue(int(defaults.landmark_count))
        self.ln_landmark_count.setToolTip("Landmarks on the surface, spread evenly by area.")
        form.addRow("Landmarks", self.ln_landmark_count)
        self.ln_field_of_view_deg = _spin(0.1, 179.0, decimals=2, step=1.0, value=defaults.field_of_view_deg)
        self.ln_field_of_view_deg.setToolTip("Edge to edge along the image's width.")
        form.addRow("Field of view [deg]", self.ln_field_of_view_deg)
        self.ln_resolution_px = QWidget()
        row = QHBoxLayout(self.ln_resolution_px)
        row.setContentsMargins(0, 0, 0, 0)
        self.ln_resolution_spins = []
        for label, value in zip(("width", "height"), defaults.resolution_px):
            spin = SpinBox()
            spin.setRange(16, 16384)
            spin.setValue(int(value))
            spin.setSuffix(" px")
            spin.setAccessibleName(f"Landmark camera resolution {label}")
            row.addWidget(spin)
            self.ln_resolution_spins.append(spin)
        row.addStretch(1)
        form.addRow("Resolution [px] (width, height)", self.ln_resolution_px)
        self.ln_camera_mrp_cb = QWidget()
        row = QHBoxLayout(self.ln_camera_mrp_cb)
        row.setContentsMargins(0, 0, 0, 0)
        self.ln_camera_mrp_spins = []
        for axis, value in zip("123", defaults.camera_mrp_cb):
            spin = _spin(-1.0, 1.0, decimals=4, step=0.05, value=float(value))
            spin.setPrefix(f"σ{axis} ")
            spin.setAccessibleName(f"Landmark camera mounting MRP {axis}")
            row.addWidget(spin)
            self.ln_camera_mrp_spins.append(spin)
        row.addStretch(1)
        self.ln_camera_mrp_cb.setToolTip(
            "The camera frame's orientation in the body frame as an MRP; the camera looks along its own +z. "
            "All zero: the camera looks along the body's +z axis.")
        form.addRow("Camera mounting [-] (MRP, camera from body)", self.ln_camera_mrp_cb)
        rows = [
            ("measurement_interval_s", "Image every [s]", 1.0, 1.0e5, 1, 60.0,
             "One image, and one filter update, this often."),
            ("pixel_noise_px", "Added pixel noise [px] (1 sigma)", 0.0, 100.0, 3, 0.1,
             "Noise on each landmark's pixel, each axis, on top of the rounding to whole pixels (0.29 px)."),
            ("min_sun_elevation_deg", "Lowest Sun elevation [deg]", -90.0, 89.9, 1, 5.0,
             "A landmark with the Sun lower above its horizon than this is not seen."),
            ("initial_position_sigma_m", "Initial position uncertainty [m] (1 sigma)", 1.0e-3, 1.0e6, 3, 10.0,
             "The filter starts this far off (one random draw) and with this uncertainty, each axis."),
            ("initial_velocity_sigma_mps", "Initial velocity uncertainty [m/s] (1 sigma)", 1.0e-6, 1.0e3, 4, 0.01,
             "As above, for velocity."),
            ("process_noise_mps2_per_sqrt_hz", "Process noise [m/s^1.5]", 0.0, 1.0e-2, 10, 1.0e-9,
             "The filter's white acceleration noise, each axis: what its gravity model and the Sun's light "
             "pressure leave out."),
        ]
        for field_name, label, low, high, decimals, step, tip in rows:
            spin = _spin(low, high, decimals=decimals, step=step, value=float(getattr(defaults, field_name)))
            spin.setToolTip(tip)
            setattr(self, f"ln_{field_name}", spin)
            form.addRow(label, spin)
        self.ln_seed = SpinBox()
        self.ln_seed.setRange(0, 2 ** 31 - 1)
        self.ln_seed.setValue(int(defaults.seed))
        self.ln_seed.setToolTip("The same seed gives the same landmarks, pixel noise and starting error in every run.")
        form.addRow("Random seed", self.ln_seed)
        layout.addWidget(self.landmark_navigation_group)

    def _landmark_navigation_to_dataclass(self) -> LandmarkNavigationConfig | None:
        if not self.landmark_navigation_group.isChecked():
            return None
        return LandmarkNavigationConfig(
            landmark_count=self.ln_landmark_count.value(),
            field_of_view_deg=self.ln_field_of_view_deg.value(),
            resolution_px=[spin.value() for spin in self.ln_resolution_spins],
            camera_mrp_cb=[spin.value() for spin in self.ln_camera_mrp_spins],
            measurement_interval_s=self.ln_measurement_interval_s.value(),
            pixel_noise_px=self.ln_pixel_noise_px.value(),
            min_sun_elevation_deg=self.ln_min_sun_elevation_deg.value(),
            initial_position_sigma_m=self.ln_initial_position_sigma_m.value(),
            initial_velocity_sigma_mps=self.ln_initial_velocity_sigma_mps.value(),
            process_noise_mps2_per_sqrt_hz=self.ln_process_noise_mps2_per_sqrt_hz.value(),
            seed=self.ln_seed.value(),
        )

    def _show_roe_law_fields(self) -> None:
        """Only the chosen ROE control law's own settings are shown."""
        impulsive = self.roe_control_law_combo.currentData() == "impulsive"
        rows = [(w, impulsive) for w in (self.roe_tolerance_m, self.roe_correction_window_days, self.roe_max_drift_m,
                                         self.roe_max_burn_fraction_of_orbit, self.roe_differential_drag,
                                         self.roe_drag_estimate_window_days)]
        rows += [(w, not impulsive) for w in (self.roe_continuous_gain, self.roe_target_refresh_s)]
        for widget, shown in rows:
            widget.setVisible(shown)
            label = self._roe_form.labelForField(widget)
            if label is not None:
                label.setVisible(shown)

    def _roe_formation_to_dataclass(self) -> RoeFormationConfig | None:
        if not self.roe_formation_group.isChecked():
            return None
        chief = self.roe_chief_spacecraft_combo.currentData()
        if chief is None:
            raise ScenarioValidationError(
                "roe_formation is enabled but no chief spacecraft is selectable – add another spacecraft to "
                "this scenario first, or uncheck 'ROE formation'"
            )
        try:
            targets = self.roe_targets.to_list()
        except ValueError as exc:
            raise ScenarioValidationError(str(exc)) from None
        return RoeFormationConfig(
            chief_spacecraft=chief,
            targets=targets,
            control_law=self.roe_control_law_combo.currentData(),
            tolerance_m=[spin.value() for spin in self.roe_tolerance_spins],
            correction_window_days=self.roe_correction_window_days.value(),
            max_drift_m=self.roe_max_drift_m.value(),
            max_burn_fraction_of_orbit=self.roe_max_burn_fraction_of_orbit.value(),
            differential_drag=self.roe_differential_drag.isChecked(),
            drag_estimate_window_days=self.roe_drag_estimate_window_days.value(),
            continuous_gain=self.roe_continuous_gain.value(),
            target_refresh_s=self.roe_target_refresh_s.value(),
        )

    def _power_to_dataclass(self) -> PowerConfig | None:
        if not self.power_group.isChecked():
            return None
        return PowerConfig(
            panel_area_m2=self.panel_area_m2.value(),
            panel_efficiency=self.panel_efficiency.value(),
            panel_normal_b=[self.panel_normal_x.value(), self.panel_normal_y.value(), self.panel_normal_z.value()],
            bus_idle_power_w=self.bus_idle_power_w.value(),
            battery_capacity_wh=self.battery_capacity_wh.value(),
            battery_initial_soc=self.battery_initial_soc.value(),
        )

    def _rf_link_to_dataclass(self) -> RFLinkConfig | None:
        if not self.rf_link_group.isChecked():
            return None
        return RFLinkConfig(
            tx_power_w=self.tx_power_w.value(),
            frequency_hz=self.frequency_ghz.value() * 1.0e9,
            data_rate_bps=self.data_rate_mbps.value() * 1.0e6,
            tx_antenna_gain_dbi=self.tx_antenna_gain_dbi.value(),
            implementation_loss_db=self.rf_implementation_loss_db.value(),
            required_ebno_db=self.required_ebno_db.value(),
            antenna_beamwidth_deg=self.rf_beamwidth_deg.value() if self.rf_beamwidth_check.isChecked() else None,
            antenna_pattern=self.rf_pattern_combo.currentData(),
            antenna_gain_table=self.rf_gain_table.to_list() if self.rf_pattern_combo.currentData() == "table" else [],
            antenna_front_to_back_db=self.rf_front_to_back_db.value(),
            antenna_boresight_b=[self.rf_boresight_x.value(), self.rf_boresight_y.value(),
                                 self.rf_boresight_z.value()] if self.rf_boresight_check.isChecked() else None,
            antenna_mount=copy.deepcopy(self._rf_antenna_mount),
        )

    def _data_handling_to_dataclass(self) -> DataHandlingConfig | None:
        if not self.data_handling_group.isChecked():
            return None
        return DataHandlingConfig(
            storage_capacity_gbit=self.dh_capacity_gbit.value(),
            instruments=self.dh_instruments.to_list(),
            transmitter_power_w=self.dh_transmitter_power_w.value(),
        )

    def _refresh_rf_pattern(self, *_args) -> None:
        """Shows the controls the chosen pattern uses, and its beamwidth."""
        pattern = self.rf_pattern_combo.currentData()
        for widget, visible in ((self.rf_front_to_back_db, pattern == "cosine"),
                                (self.rf_gain_table, pattern == "table")):
            widget.setVisible(visible)
            label = self._rf_form.labelForField(widget)
            if label is not None:
                label.setVisible(visible)
        self.tx_antenna_gain_dbi.setEnabled(pattern != "table")  # the table's 0 deg row is the peak
        text = ""
        if pattern == "cosine":
            from ..engine import link_budget

            gain = self.tx_antenna_gain_dbi.value()
            if gain < 10.0 * math.log10(2.0):
                text = "A patch needs a peak gain of at least 3.01 dBi."
            else:
                n = link_budget.cosine_exponent(gain)
                rf = RFLinkConfig(1.0, 1.0, 1.0, tx_antenna_gain_dbi=gain, antenna_pattern="cosine")
                text = (f"n = {n:.2f}, half-power beamwidth {link_budget.half_power_beamwidth_deg(rf):.0f}°. "
                        "The model takes the gain as the directivity, so a real patch's beam is narrower: a "
                        "datasheet table is closer. The pattern applies the pointing loss: leave it out of the "
                        "implementation loss.")
        elif pattern == "table":
            text = ("The 0° row is the peak gain; TX antenna gain above is not used. The table applies the "
                    "pointing loss: leave it out of the implementation loss.")
        self.rf_pattern_hint.setText(text)
        self.rf_pattern_hint.setVisible(bool(text))


def _hbox(*widgets: QWidget) -> QWidget:
    container = QWidget()
    box = QHBoxLayout(container)
    box.setContentsMargins(0, 0, 0, 0)
    for w in widgets:
        box.addWidget(w)
    return container


def applied_summary(name: str, values: dict) -> str:
    """One line on what applying a 3D model wrote into spacecraft ``name``
    (``values`` from ``model3d.applied_values``)."""
    parts = []
    if "dry_mass_kg" in values:
        offset_m = math.sqrt(sum(float(v) ** 2 for v in values["center_of_mass_b_m"]))
        parts.append(f"dry mass {values['dry_mass_kg']:.4g} kg, center of mass {100.0 * offset_m:.1f} cm "
                     "from B, inertia")
    if "facets" in values:
        parts.append(f"{len(values['facets'])} facets")
    if not parts:
        return f"Stored the 3D model of {name!r} (nothing applied: see its Use tab)"
    return f"Applied the 3D model of {name!r}: {', '.join(parts)}"


def _title_without_form(code: str) -> str | None:
    """The title :meth:`SpacecraftEditorDialog.field_title` gives ``code``
    when it needs no form: an orbit type or anomaly's, or "" for a code
    that names no spacecraft field (most words of a message). None when
    the form's widget for it is needed."""
    if code in ORBIT_TYPE_LABELS:
        return ORBIT_TYPE_LABELS[code]
    if code.removeprefix("orbit.") in ANOMALY_LABELS:  # its row's label is the anomaly-type list
        return ANOMALY_LABELS[code.removeprefix("orbit.")]
    top = code.split(".")[0]
    if top in _ORBIT_WIDGETS and "." not in code:
        code, top = f"orbit.{code}", "orbit"
    if top not in _TOP_FIELDS or (top == "orbit" and code.split(".")[-1] not in _ORBIT_WIDGETS):
        return ""
    return None


def _problem_text(message: str, title_for, other_titles=None) -> str:
    """``message`` with its field codes as ``title_for`` gives them, and
    the scenario's codes as ``other_titles`` does. "orbit: classical_elements
    orbit: ..." reads "Orbit (Classical elements): ..."."""
    message = re.sub(r"^([^:]*: )?orbit: (\w+) orbit\b",  # after the spacecraft's name, when it has one
                     lambda m: f"{m.group(1) or ''}Orbit ({ORBIT_TYPE_LABELS.get(m.group(2), m.group(2))})",
                     message)
    return labelled(message, lambda code: title_for(code) or (other_titles(code) if other_titles else ""))


def _spacecraft_field_codes() -> list:
    """Every code a spacecraft's field can have: its fields, the fields of
    each of its sections ("station_keeping.thrust_n", and of a list's
    items), and the orbit's ("orbit.eccentricity")."""
    hints = typing.get_type_hints(SpacecraftConfig)
    codes = [f"orbit.{name}" for name in _ORBIT_WIDGETS]
    for top in dataclasses.fields(SpacecraftConfig):
        codes.append(top.name)
        for kind in (hints[top.name], *typing.get_args(hints[top.name])):
            for inner in (kind, *typing.get_args(kind)):
                if dataclasses.is_dataclass(inner) and top.name != "orbit":
                    codes += [f"{top.name}.{f.name}" for f in dataclasses.fields(inner)]
    return list(dict.fromkeys(codes))


_label_titles: dict = {}  # code -> a new spacecraft's form's title for it: the same for every SpacecraftLabels
_label_form: list = []  # the form prepare_labels() builds a section per turn, until its titles are read


def prepare_labels(parent: QWidget) -> None:
    """Build the form the labels are read from a section per event-loop
    turn, and read it when complete, so the first message about a
    spacecraft does not build all of it at once (0.4 s once per process).
    The main window calls it when start-up has settled; the form is its
    hidden child, so a window closed first takes it along."""
    if _label_titles or _label_form:
        return
    form = SpacecraftEditorDialog(parent=parent, embedded=True)
    form.hide()
    _label_form.append(form)
    form.section_built.connect(_on_label_section_built)
    form.destroyed.connect(_label_form.clear)


def _on_label_section_built() -> None:
    if _label_form and not _label_form[0]._pending_sections:
        _read_labels()


def _read_labels(*codes: str) -> None:
    """The titles of every code of the schema, and of ``codes``, from the
    prepared form (finished at once) or a new one; the form is deleted."""
    form = _label_form.pop() if _label_form else SpacecraftEditorDialog(embedded=True)
    try:
        for each in [*([] if _label_titles else _spacecraft_field_codes()), *codes]:
            _label_titles[each] = form.field_title(each)
    finally:
        form.deleteLater()  # its sections built while it was read call _on_label_section_built: no form left, nothing


class SpacecraftLabels:
    """The titles a spacecraft form gives its fields, for messages about a
    spacecraft whose page has no form yet, without keeping a form: one is
    built for every code of the schema (:func:`prepare_labels`, or at the
    first title asked for), read and deleted (it was 1,000 hidden widgets
    every theme switch restyled). A code outside the schema
    ("fsw_params.k") gets its own form once. The titles are those of a new
    spacecraft's form, as before."""

    def __init__(self, other_titles=None) -> None:
        self.other_titles = other_titles  # the scenario's titles, as SpacecraftEditorDialog.other_titles

    def field_title(self, code: str) -> str:
        known = _title_without_form(code)
        if known is not None:
            return known
        if code not in _label_titles:
            _read_labels(code)
        return _label_titles[code]

    def problem_text(self, message: str) -> str:
        return _problem_text(message, self.field_title, self.other_titles)


def _devices_import(provider, spacecraft: str):
    """The scenario's IDM-CIC devices import record of ``spacecraft``, or None."""
    records = provider() if provider is not None else []
    return next((r for r in records if r.spacecraft == spacecraft and r.target == "devices"), None)


def _target_import(provider, spacecraft: str, target: str):
    """The scenario's import record of ``spacecraft``'s ``target``, or None."""
    records = provider() if provider is not None else []
    return next((r for r in records if r.spacecraft == spacecraft and r.target == target), None)


def power_import_message(lines: list) -> str:
    """What setting the power budget values from an IDM-CIC model did
    (``ImportSummary.power_set``), in a sentence."""
    return "Power budget from the IDM-CIC model: " + "; ".join(lines) + "." if lines else ""


def device_import_message(result) -> str:
    """What adding the devices found in an IDM-CIC model did, in a line or
    two (``idm_devices.DeviceResult``)."""
    from ..idm_devices import CANNOT_TAKE

    added = [d.name for d in result.sensors + result.actuators]
    text = (f"Added {len(added)} device(s) found in the IDM-CIC model: {', '.join(added)}." if added else
            "No device found in the IDM-CIC model was added." if not result.equipment else "")
    if result.equipment:
        text = (text + " " if text else "") + (
            f"Added {len(result.equipment)} thruster(s) to the 3D model's equipment: "
            f"{', '.join(e.name for e in result.equipment)}.")
    refused = [(name, why) for name, why in result.skipped if why.startswith(CANNOT_TAKE)]
    if refused:
        text += " Chosen but not added: " + "; ".join(f"{name} ({why})" for name, why in refused) + "."
    others = len(result.skipped) - len(refused)
    if others:
        text += (f" {others} other device(s) found were not added (the import dialog's Devices found table says "
                 "why for each).")
    return text


def _model_import(provider, spacecraft: str):
    """The scenario's 3D model import record of ``spacecraft``, or None."""
    records = provider() if provider is not None else []
    return next((r for r in records if r.spacecraft == spacecraft and r.target == "model"), None)


class SpacecraftListWidget(QWidget):
    """A list of spacecraft with Add/Edit/Remove, backed by a plain list
    of :class:`SpacecraftConfig`. Emits :attr:`changed` whenever that list
    changes (add, edit, remove, or reorder).
    """

    changed = Signal()
    reloaded = Signal()  # from_list() replaced every entry (a load, an undo): not an edit
    # Values a generator computed into the spacecraft it added (ValueMark list, Phase 5b).
    value_marks_made = Signal(list)
    # A spacecraft added from a preset (PresetRecord, Phase 5b).
    preset_used = Signal(object)
    # An IDM-CIC import record made through a 3D model editor opened from here (see SpacecraftEditorDialog).
    import_recorded = Signal(object)
    # Parts renamed in a 3D model editor: the spacecraft's name and {old name: new name}. Contact studies name parts.
    parts_renamed = Signal(str, dict)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._configs: list[SpacecraftConfig] = []
        # Set by the owning ScenarioEditorWidget (see set_central_body_provider)
        # so "Generate Walker constellation..." always uses this scenario's
        # ACTUAL current central body, never an independently-selectable one
        # that could silently drift out of sync with it. Falls back to
        # "earth" when unset (e.g. this widget used standalone in a test).
        self._central_body_provider = None
        self._gravity_degree_provider = None  # the scenario's gravity degree: J2 for the generators
        # Set by the owning ScenarioEditorWidget (see
        # set_simulation_mode_provider) so every SpacecraftEditorDialog
        # this widget opens reflects the scenario's CURRENT simulation
        # mode. Falls back to "full_attitude" when unset (e.g. this widget
        # used standalone in a test) -- see Scenario.simulation_mode's
        # docstring.
        self._simulation_mode_provider = None
        # Set by the owning ScenarioEditorWidget (see
        # set_ground_station_names_provider) so every SpacecraftEditorDialog
        # this widget opens can populate comms_pointing's
        # target_ground_station combo with this scenario's CURRENT ground
        # stations -- same pattern as _central_body_provider/
        # _simulation_mode_provider above. Falls back to an empty list when
        # unset (e.g. this widget used standalone in a test).
        self._ground_station_names_provider = None
        # Set by the owning ScenarioEditorWidget (see set_epoch_provider)
        # so every SpacecraftEditorDialog this widget opens can pass it
        # straight down to OrbitIcWidget's own "Compute RAAN for LTAN..."
        # button -- same provider pattern as the two above.
        self._epoch_provider = None
        self._epoch_setter = None  # set_epoch_setter: an orbit imported from an OPM can move the epoch
        # Set by the owning ScenarioEditorWidget (see set_base_dir_provider):
        # the scenario file's folder, for a 3D model's mesh paths.
        self._base_dir_provider = None
        self._imports_provider = None  # set_imports_provider
        # The open 3D model editors (windows of their own), by the name of the spacecraft they edit.
        self._model_editors: dict = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        # The empty state, in the list's place while there is no spacecraft:
        # what to do first, not a blank box over the buttons. The list is
        # as tall as its rows (UI audit UI-05).
        self.empty_state = EmptyState("No spacecraft", "A run needs one. Choose a satellite... shows those of "
                                      "the examples and your own; Add starts with a small one.", "Add spacecraft",
                                      compact=True)
        self.empty_state.button.clicked.connect(lambda: self._on_add())
        self.empty_label = self.empty_state  # the name the guide's tests know it by
        self.list_stack = EmptyStack(self.list_widget, self.empty_state, fit_rows=True)
        layout.addWidget(self.list_stack)

        # Two rows, not one: all 5 buttons in a single QHBoxLayout needed
        # ~700px to avoid truncating/hiding the last one or two -- more
        # than this panel reliably gets now that MainWindow's splitter
        # gives the left pane less width than the right (see that
        # change's own comment). Row 1 is the everyday list-editing
        # actions; row 2 is the one-off bulk-generation action.
        # Each row wraps when the page is narrower than it (M4a: the three
        # generators made the Spacecraft page scroll sideways at 1280 px).
        self.add_button = QPushButton("Add")
        self.edit_button = QPushButton("Edit")  # opens its page (U-01), not a dialog
        self.remove_button = QPushButton("Remove")
        self.choose_satellite_button = QPushButton("Choose a satellite...")
        self.choose_satellite_button.setToolTip("A new spacecraft from the gallery: all satellites of the examples "
                                                "and your own, with pictures.")
        self.save_satellite_button = QPushButton("Save to gallery...")
        self.save_satellite_button.setToolTip("Save the selected spacecraft with everything on board, to use it in "
                                              "other scenarios too.")
        layout.addWidget(flow_row(self.add_button, self.choose_satellite_button, self.edit_button,
                                  self.save_satellite_button, self.remove_button))

        self.generate_constellation_button = QPushButton("Generate Walker constellation...")
        self.generate_phasing_formation_button = QPushButton("Generate phasing formation...")
        self.generate_roe_formation_button = QPushButton("Generate ROE formation...")
        for widget in (self.list_widget, self.add_button, self.remove_button, self.empty_state.button):
            tag(widget, "spacecraft")  # the scenario's list (gui.field_paths)
        self.generate_roe_formation_button.setToolTip(
            "Adds a follower flying in formation with a chosen spacecraft, set by relative orbital elements "
            "(for example a passively safe helix), held by impulsive burns or Basilisk's mean-element feedback.")
        layout.addWidget(flow_row(self.generate_constellation_button, self.generate_phasing_formation_button,
                                  self.generate_roe_formation_button))
        layout.addStretch(1)  # a short list leaves the room below the buttons

        self.add_button.clicked.connect(self._on_add)
        self.choose_satellite_button.clicked.connect(self._on_choose_satellite)
        self.save_satellite_button.clicked.connect(self._on_save_satellite)
        self.edit_button.clicked.connect(self._on_edit)
        self.remove_button.clicked.connect(self._on_remove)
        self.generate_constellation_button.clicked.connect(self._on_generate_constellation)
        self.generate_phasing_formation_button.clicked.connect(self._on_generate_phasing_formation)
        self.generate_roe_formation_button.clicked.connect(self._on_generate_roe_formation)
        self.list_widget.itemDoubleClicked.connect(lambda _item: self._on_edit())
        self.list_widget.currentRowChanged.connect(lambda _row: self._update_list_state())
        # One Add while the list is empty: the empty state's (Choose a satellite... and the generators stay).
        self.list_stack.hide_while_empty(self.add_button, self.edit_button, self.save_satellite_button,
                                         self.remove_button)
        self._update_list_state()

    def _update_list_state(self) -> None:
        """The empty state while there is no spacecraft; Edit, Save to gallery
        and Remove only with one selected."""
        empty = not self._configs
        self.list_stack.refresh(empty)
        selected = self.list_widget.currentRow() >= 0
        for button in (self.edit_button, self.save_satellite_button, self.remove_button):
            set_off_reason(button, selected, "Off: select a spacecraft in the list first.")

    def set_central_body_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning the
        scenario's current central-body name, e.g.
        ``lambda: self._gravity.central_body`` from ``ScenarioEditorWidget``.
        """
        self._central_body_provider = provider

    def set_gravity_degree_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning the scenario's
        ``gravity.central_body_degree``: with 2 or more the run models J2,
        and the generators place satellites by their mean elements."""
        self._gravity_degree_provider = provider

    def _simulated_j2(self, central_body: str) -> float:
        from ..engine.constellation import simulated_j2

        degree = self._gravity_degree_provider() if self._gravity_degree_provider else 0
        return simulated_j2(central_body, degree)

    def set_simulation_mode_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning the
        scenario's current ``simulation_mode`` ("full_attitude" or
        "orbit_only"), e.g. ``lambda: self.simulation_mode_combo.currentData()``
        from ``ScenarioEditorWidget``.
        """
        self._simulation_mode_provider = provider

    def set_ground_station_names_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning this
        scenario's current ground-station names, e.g.
        ``lambda: [gs.name for gs in self.ground_station_list.to_list()]``
        from ``ScenarioEditorWidget``.
        """
        self._ground_station_names_provider = provider

    def set_epoch_provider(self, provider) -> None:
        """``provider`` is a zero-argument callable returning this
        scenario's current ``epoch_utc`` string, e.g.
        ``lambda: self.epoch_edit.text().strip()`` from
        ``ScenarioEditorWidget``.
        """
        self._epoch_provider = provider

    def set_epoch_setter(self, setter) -> None:
        """``setter(epoch_utc)`` sets the scenario epoch: an orbit imported
        from an OPM at another time moves it, when the user agrees."""
        self._epoch_setter = setter

    def set_base_dir_provider(self, provider) -> None:
        """``provider`` returns the scenario file's folder (a Path) or None
        while it is unsaved: where a 3D model's relative mesh paths start."""
        self._base_dir_provider = provider

    def set_imports_provider(self, provider) -> None:
        """``provider`` returns the scenario's import records, so a 3D model
        re-import compares with the last one."""
        self._imports_provider = provider

    def _simulation_mode(self) -> str:
        return self._simulation_mode_provider() if self._simulation_mode_provider else "full_attitude"

    def _ground_station_names(self) -> list[str]:
        return self._ground_station_names_provider() if self._ground_station_names_provider else []

    def _refresh_list(self) -> None:
        self.list_widget.clear()
        for config in self._configs:
            self.list_widget.addItem(QListWidgetItem(config.name))
        self._update_list_state()

    def _on_add(self) -> None:
        existing_names = {c.name for c in self._configs}
        dialog = SpacecraftEditorDialog(parent=self, other_spacecraft_names=sorted(existing_names),
                                         simulation_mode=self._simulation_mode(),
                                         ground_station_names=self._ground_station_names(),
                                         epoch_provider=self._epoch_provider, epoch_setter=self._epoch_setter,
                                         central_body_provider=self._central_body_provider,
                                         base_dir_provider=self._base_dir_provider,
                                         imports_provider=self._imports_provider)
        # default name must be unique so QListWidget entries stay distinguishable
        base_name = dialog.name_edit.text()
        candidate, n = base_name, 1
        while candidate in existing_names:
            n += 1
            candidate = f"{base_name}-{n}"
        dialog.name_edit.setText(candidate)
        if self._add_inline(dialog, "Added spacecraft {!r}"):
            return
        if dialog.exec() == QDialog.DialogCode.Accepted:
            config = dialog.to_dataclass()
            for record in dialog.pending_imports():
                self.import_recorded.emit(record)
            if config.name in existing_names:
                report(self, f"Not added: a spacecraft named {config.name!r} already exists", kind="warning")
                return
            self._configs.append(config)
            self._refresh_list()
            self.list_widget.setCurrentRow(len(self._configs) - 1)
            show_toast(self.window(), f"Added spacecraft {config.name!r}")
            self.changed.emit()

    def _add_inline(self, dialog, message: str, before_changed=None) -> bool:
        """In the Scenario editor (M4b): add the spacecraft ``dialog`` holds
        and open its page; no dialog is shown. False on a list used alone."""
        if getattr(self, "_edit_handler", None) is None:
            return False
        config = dialog.to_dataclass()
        dialog.deleteLater()
        self._configs.append(config)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._configs) - 1)
        show_toast(self.window(), message.format(config.name))
        if before_changed is not None:
            before_changed(config)
        self.changed.emit()
        self._edit_handler(len(self._configs) - 1)
        return True

    def set_scenario_setup(self, provider, setter, problem_of, saved_from=None) -> None:
        """What the satellite gallery needs of the scenario: ``provider()``
        its settings (``satellite_gallery.Setup``), ``setter(setup)`` puts
        changed ones into it, and ``problem_of(row, spacecraft, setup)``
        says what would not fit with ``spacecraft`` in ``row`` (None: a new
        one), "" when nothing. To save ``row`` into the gallery,
        ``saved_from(row)`` gives the title of the satellite it was made of
        ("" for none) and the problem of its page ("" for none)."""
        self._setup_provider, self._setup_setter, self._setup_problem = provider, setter, problem_of
        self._saved_from = saved_from

    def _choose_satellite(self, row: int | None):
        """The gallery, for ``row`` or a new spacecraft: the dialog when it
        was accepted, else None. The scenario then has the settings that
        were ticked there."""
        from ..engine.satellite_gallery import Setup
        from .satellite_gallery_dialog import SatelliteGalleryDialog

        problem_of = getattr(self, "_setup_problem", None)
        provider = getattr(self, "_setup_provider", None)
        setup = provider() if provider else Setup(orbit_only=self._simulation_mode() == "orbit_only")
        dialog = SatelliteGalleryDialog(
            setup, None if row is None else self._configs[row], {c.name for c in self._configs}, parent=self,
            problem_of=(lambda spacecraft, wanted: problem_of(row, spacecraft, wanted)) if problem_of else None)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()  # once this click is done: the caller still reads it (decision FAST-8)
        if not accepted or dialog.result_spacecraft is None:
            return None
        if provider and dialog.result_setup() != setup:
            self._setup_setter(dialog.result_setup())
        return dialog

    def _record_preset(self, title: str, config, before=None) -> None:
        """The satellite and the values it gave, as added (Phase 5b); of a
        swap, those that differ from ``before``."""
        from datetime import UTC, datetime

        from ..schema.scenario import PresetRecord, preset_values

        values, old = preset_values(config), {} if before is None else preset_values(before)
        values = {name: value for name, value in values.items() if name not in old or old[name] != value}
        self.preset_used.emit(PresetRecord(config.name, title, values,
                                           datetime.now(UTC).isoformat(timespec="seconds")))

    def _on_choose_satellite(self) -> None:
        gallery = self._choose_satellite(None)
        if gallery is None:
            return
        config, title = gallery.result_spacecraft, gallery.satellite().title
        self._configs.append(config)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._configs) - 1)
        self._record_preset(title, config)
        show_toast(self.window(), f"Added spacecraft {config.name!r}")
        self.changed.emit()
        if getattr(self, "_edit_handler", None) is not None:
            self._edit_handler(len(self._configs) - 1)

    def swap_satellite(self, row: int) -> None:
        """Choose another satellite for the spacecraft in ``row``: the
        gallery shows what changes first, and Undo takes it back."""
        name = self._configs[row].name
        if name in self._model_editors:
            self._model_editors[name].show_window()
            report(self, f"The 3D model editor of {name!r} is open. Close it first: its OK would bring the old "
                         "satellite's model back.", kind="warning")
            return
        gallery = self._choose_satellite(row)
        if gallery is None:
            return
        self._record_preset(gallery.satellite().title, gallery.result_spacecraft, before=self._configs[row])
        self.replace_config(row, gallery.result_spacecraft)
        show_toast(self.window(), f"{name!r} is now: {gallery.satellite().name}. Undo brings the old one back.")

    def _on_save_satellite(self) -> None:
        if self.list_widget.currentRow() >= 0:
            self.save_satellite(self.list_widget.currentRow())

    def save_satellite(self, row: int) -> None:
        """Save the spacecraft in ``row`` into the gallery, for every
        scenario (``engine.own_satellites``). The scenario does not change."""
        from ..engine.satellite_gallery import Setup
        from .satellite_save_dialog import SaveSatelliteDialog

        provider, saved_from = getattr(self, "_setup_provider", None), getattr(self, "_saved_from", None)
        setup = provider() if provider else Setup(orbit_only=self._simulation_mode() == "orbit_only")
        made_of, problem = saved_from(row) if saved_from else ("", "")
        if problem:
            report(self, f"Not saved to the gallery. Solve this first: {problem}", kind="warning")
            return
        dialog = SaveSatelliteDialog(self._configs[row], setup,
                                     self._base_dir_provider() if self._base_dir_provider else None, made_of, self)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        if accepted and dialog.satellite is not None:
            show_toast(self.window(), f"Saved {dialog.satellite.name} to the gallery. Choose a satellite... has it in "
                                      "every scenario.")
        dialog.deleteLater()

    def set_edit_handler(self, handler) -> None:
        """``handler(row)`` replaces the editor dialog that Edit and a
        double-click open: the Scenario Editor shows the spacecraft's page
        in its tree instead (docs/ux-audit.md U-01, U-11)."""
        self._edit_handler = handler

    def replace_config(self, row: int, config) -> None:
        """Put ``config`` in ``row``, as an edit in the spacecraft's page
        does: the list's text follows, and :attr:`changed` is emitted."""
        self._follow_rename(self._configs[row].name, config.name)
        self._configs[row] = config
        self.list_widget.item(row).setText(config.name)
        self.changed.emit()

    def _on_edit(self) -> None:
        row = self.list_widget.currentRow()
        if row >= 0 and getattr(self, "_edit_handler", None) is not None:
            self._edit_handler(row)
        elif row >= 0:
            self.edit_spacecraft(row)

    def edit_spacecraft_named(self, name: str, path: str = "", message: str = "") -> None:
        """Open the editor for the spacecraft ``name``, at the problem
        ``message`` about its field ``path`` when given (Problems, U-12)."""
        names = [config.name for config in self._configs]
        if name in names:
            self.list_widget.setCurrentRow(names.index(name))
            self.edit_spacecraft(names.index(name), path, message)

    def edit_spacecraft(self, row: int, path: str = "", message: str = "") -> None:
        other_names = sorted(c.name for i, c in enumerate(self._configs) if i != row)
        dialog = SpacecraftEditorDialog(config=self._configs[row], parent=self, other_spacecraft_names=other_names,
                                         simulation_mode=self._simulation_mode(),
                                         ground_station_names=self._ground_station_names(),
                                         epoch_provider=self._epoch_provider, epoch_setter=self._epoch_setter,
                                         central_body_provider=self._central_body_provider,
                                         base_dir_provider=self._base_dir_provider,
                                         imports_provider=self._imports_provider)
        if message:
            dialog.show_problem(path, message)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_config = dialog.to_dataclass()
            other_names = {c.name for i, c in enumerate(self._configs) if i != row}
            if new_config.name in other_names:
                report(self, f"Not saved: a spacecraft named {new_config.name!r} already exists", kind="warning")
                return
            for record in dialog.pending_imports():
                self.import_recorded.emit(record)
            self._follow_rename(self._configs[row].name, new_config.name)
            self._configs[row] = new_config
            self._refresh_list()
            self.list_widget.setCurrentRow(row)
            show_toast(self.window(), f"Updated spacecraft {new_config.name!r}")
            self.changed.emit()

    def open_model_editor(self, row: int):
        """Open the 3D model editor for spacecraft ``row`` (the toolbar's
        3D Model entry, and a spacecraft page's 3D model tab), as a window
        of its own; one per spacecraft, so a second request brings the open
        one to the front. Returns the editor. Its OK stores the model in the
        spacecraft and writes what it applies (mass, center of mass,
        inertia, facets), as the spacecraft as it is then: edits made
        meanwhile elsewhere are kept."""
        from .model_editor_dialog import ModelEditorDialog

        config = self._configs[row]
        editor = self._model_editors.get(config.name)
        if editor is not None:
            editor.show_window()
            return editor
        editor = ModelEditorDialog(config.model, spacecraft_name=config.name, base_dir=self._base_dir_provider,
                                   parent=self, simulation_mode=self._simulation_mode(), devices=config,
                                   previous_import=_model_import(self._imports_provider, config.name))
        editor.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        editor.accept_check = lambda editor=editor: self._model_editor_problem(editor)
        editor.accepted.connect(lambda editor=editor: self._apply_model_editor(editor))
        editor.finished.connect(lambda _result, editor=editor: self._forget_model_editor(editor))
        self._model_editors[config.name] = editor
        editor.show_window()
        return editor

    def model_editors(self) -> list:
        """The 3D model editors open on this scenario's spacecraft."""
        return list(self._model_editors.values())

    def close_model_editors(self) -> None:
        """Close every open 3D model editor without applying it (the
        scenario is being replaced or closed, as the user agreed)."""
        for editor in self.model_editors():
            editor.discard()
        self._model_editors.clear()

    def _forget_model_editor(self, editor) -> None:
        self._model_editors = {name: e for name, e in self._model_editors.items() if e is not editor}

    def _follow_rename(self, old: str, new: str) -> None:
        """A spacecraft renamed: its open 3D model editor follows it."""
        if old != new and old in self._model_editors:
            editor = self._model_editors.pop(old)
            editor.set_spacecraft_name(new)
            self._model_editors[new] = editor

    def _model_editor_problem(self, editor) -> str:
        """Why the editor's OK cannot be applied now ('' when it can)."""
        if any(config.name == editor.spacecraft_name for config in self._configs):
            return ""
        return (f"There is no spacecraft named {editor.spacecraft_name!r} in the scenario any more, so this model "
                "cannot be applied to it. Cancel closes the editor without applying it.")

    def _apply_model_editor(self, editor) -> None:
        """The 3D model editor's OK: the model, the mounts and what the model
        applies, into the spacecraft as it is now."""
        from ..model3d import model as model3d
        from ..schema import references
        from .model_editor_dialog import apply_device_mounts

        row = next((i for i, config in enumerate(self._configs) if config.name == editor.spacecraft_name), None)
        if row is None:  # _model_editor_problem kept the window open: not reached from the window
            return
        if editor.import_record() is not None:
            self.import_recorded.emit(editor.import_record())
        base_dir = self._base_dir_provider() if self._base_dir_provider else None
        new_config = copy.deepcopy(self._configs[row])
        new_config.model = editor.model()
        shift = getattr(editor, "origin_shift", lambda: None)()
        if shift:  # an IDM-CIC import moved the origin: the rest of the spacecraft moves with it
            from ..model3d.origin import move_spacecraft_origin, shift_record_values

            move_spacecraft_origin(new_config, shift)
            previous = _devices_import(self._imports_provider, new_config.name)
            if previous is not None:
                self.import_recorded.emit(dataclasses.replace(previous,
                                                              values=shift_record_values(previous.values, shift)))
        apply_device_mounts(new_config, editor.devices())
        names = editor.renamed_parts()
        if names:
            references.follow_part_names(new_config, names)
            self.parts_renamed.emit(new_config.name, names)
        orbit_only = self._simulation_mode() == "orbit_only"
        device_message = ""
        if editor.device_import() is not None and not orbit_only:
            from .. import history, idm_import

            previous = _devices_import(self._imports_provider, new_config.name)
            shim = SimpleNamespace(spacecraft=[new_config], imports=[previous] if previous is not None else [])
            result = idm_import.add_devices(shim, new_config.name, *editor.device_import(), history.current_author())
            if result.values:
                self.import_recorded.emit(shim.imports[-1])
            device_message = " " + device_import_message(result)
        if editor.power_import() is not None and not orbit_only:
            from .. import history, idm_import

            previous = _target_import(self._imports_provider, new_config.name, "power")
            shim = SimpleNamespace(spacecraft=[new_config], imports=[previous] if previous is not None else [])
            summary = SimpleNamespace(power_set=[])
            try:
                if idm_import.apply_power(shim, new_config.name, *editor.power_import(), history.current_author(),
                                          summary):
                    self.import_recorded.emit(shim.imports[-1])
                device_message += " " + power_import_message(summary.power_set)
            except idm_import.IdmError as exc:
                device_message += f" The power budget values from the IDM-CIC model were not set: {exc}."
        target = SimpleNamespace(model=new_config.model, solar_arrays=[] if orbit_only else new_config.solar_arrays)
        derived = model3d.derive(new_config.model, base_dir)
        values = model3d.applied_values(target, derived, orbit_only=orbit_only)
        for name, value in values.items():
            setattr(new_config, name, value)
        self._configs[row] = new_config
        self._refresh_list()
        self.list_widget.setCurrentRow(row)
        show_toast(self.window(), applied_summary(new_config.name, values) + device_message,
                   duration_ms=5000)  # [ms]
        self.changed.emit()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        name = self._configs[row].name
        del self._configs[row]
        self._refresh_list()
        show_toast(self.window(), f"Removed spacecraft {name!r}", kind="info")
        self.changed.emit()

    def _on_generate_constellation(self) -> None:
        from ..engine.constellation import generate_walker_constellation
        from .constellation_dialog import WalkerConstellationDialog

        central_body = self._central_body_provider() if self._central_body_provider else "earth"
        dialog = WalkerConstellationDialog([c.name for c in self._configs], central_body=central_body, parent=self,
                                           with_station_keeping=[c.name for c in self._configs
                                                                 if c.station_keeping is not None])
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()  # once this click is done: its values are read below (decision FAST-8)
        if not accepted:
            return

        request = dialog.to_request()
        template_name = dialog.selected_template_name()
        if template_name is not None:
            template = next(c for c in self._configs if c.name == template_name)
        else:
            from ..model3d.satellites import default_spacecraft_values

            fresh = default_spacecraft_values(orbit_only=self._simulation_mode() == "orbit_only")
            template = SpacecraftConfig(name="template", orbit=OrbitIC(
                type="classical_elements", semi_major_axis_km=7000.0, eccentricity=0.0,
                inclination_deg=0.0, raan_deg=0.0, arg_periapsis_deg=0.0, true_anomaly_deg=0.0,
            ), **fresh)  # the stock 3D model, applied (decision MDL-3)

        try:
            generated = generate_walker_constellation(request, template, j2=self._simulated_j2(central_body))
        except ScenarioValidationError as exc:
            report(self, f"Could not make the constellation: {exc}")
            return

        existing_names = {c.name for c in self._configs}
        colliding = [s.name for s in generated if s.name in existing_names]
        if colliding:
            report(self, f"Not added: the scenario already has spacecraft named {colliding}; change the name "
                         "prefix and try again", kind="warning")
            return

        self._configs.extend(generated)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._configs) - 1)
        from datetime import UTC, datetime

        from ..engine.constellation import walker_value_marks

        self.value_marks_made.emit(walker_value_marks(
            request, generated, j2=self._simulated_j2(central_body), inclination_source=dialog.inclination_source(),
            time_utc=datetime.now(UTC).isoformat(timespec="seconds")))
        held = sum(1 for sc in generated if sc.phasing_keeping is not None) if request.phasing_keeping else 0
        show_toast(self.window(), f"Generated {len(generated)} constellation spacecraft"
                   + (f"; {held} hold their plane's spacing" if held else ""))
        self.changed.emit()

    def _on_generate_phasing_formation(self) -> None:
        from .phasing_formation_dialog import PhasingFormationDialog

        central_body = self._central_body_provider() if self._central_body_provider else "earth"
        dialog = PhasingFormationDialog([c.name for c in self._configs], central_body=central_body, parent=self,
                                        spacecraft=self._configs)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()  # once this click is done: its values are read below (decision FAST-8)
        if not accepted:
            return

        request = dialog.to_request()
        chief = next(c for c in self._configs if c.name == dialog.selected_chief_name())
        template_name = dialog.selected_template_name()
        template = next((c for c in self._configs if c.name == template_name), chief)

        existing_names = {c.name for c in self._configs}
        if request.follower_name in existing_names:
            report(self, f"Not added: a spacecraft named {request.follower_name!r} already exists", kind="warning")
            return

        # engine.formation imports Basilisk lazily (at generate_phasing_follower()
        # call time, not at this module's own import time -- see that
        # module's docstring), so a missing/unbuilt Basilisk only surfaces
        # here, same "clear error, not a traceback" pattern every other
        # Basilisk-needing GUI action already uses (gui.run_worker).
        from ..engine.formation import generate_phasing_follower

        try:
            follower = generate_phasing_follower(request, chief, template, central_body,
                                                 j2=self._simulated_j2(central_body))
        except ImportError as exc:
            report(self, f"Could not make the phasing formation: Basilisk is not installed ({exc}).\n"
                         "The follower's orbit comes from Basilisk's Hill-frame transform; see "
                         "the user manual, chapter 2, \"Install it\".")
            return
        except ScenarioValidationError as exc:
            report(self, f"Could not make the phasing formation: {exc}")
            return

        chief.station_keeping = dialog.chief_station_keeping()  # the chief section of the dialog
        self._configs.append(follower)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._configs) - 1)
        show_toast(self.window(), f"Generated phasing follower {follower.name!r}")
        self.changed.emit()

    def _on_generate_roe_formation(self) -> None:
        from .roe_formation_dialog import RoeFormationDialog

        central_body = self._central_body_provider() if self._central_body_provider else "earth"
        dialog = RoeFormationDialog([c.name for c in self._configs], central_body=central_body, parent=self,
                                    spacecraft=self._configs)
        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        dialog.deleteLater()  # once this click is done: its values are read below (decision FAST-8)
        if not accepted:
            return

        chief = next(c for c in self._configs if c.name == dialog.selected_chief_name())
        template = next((c for c in self._configs if c.name == dialog.selected_template_name()), chief)
        if dialog.follower_name() in {c.name for c in self._configs}:
            report(self, f"Not added: a spacecraft named {dialog.follower_name()!r} already exists", kind="warning")
            return

        # engine.roe_formation imports Basilisk at module level: the
        # follower is placed with its mean/osculating element mapping.
        try:
            from ..engine.roe_formation import generate_roe_follower

            follower = generate_roe_follower(chief, template, dialog.follower_name(), dialog.roe_m(),
                                             dialog.control_law())
        except ImportError as exc:
            report(self, f"Could not make the ROE formation: Basilisk is not installed ({exc}).\n"
                         "The follower is placed with Basilisk's mean/osculating element mapping; see "
                         "the user manual, chapter 2, \"Install it\".")
            return
        except ScenarioValidationError as exc:
            report(self, f"Could not make the ROE formation: {exc}")
            return

        self._configs.append(follower)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._configs) - 1)
        show_toast(self.window(), f"Generated ROE follower {follower.name!r}")
        self.changed.emit()

    def to_list(self) -> list[SpacecraftConfig]:
        return list(self._configs)

    def from_list(self, configs: list[SpacecraftConfig]) -> None:
        self._configs = list(configs)
        self._refresh_list()
        self.reloaded.emit()
