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

"""Every numeric and on/off setting of a scenario, as wizard pages.

A real user found the template "Customize" wizards "very incomplete":
each exposed a hand-picked handful of fields (5-20% of its template's
settings -- template 05's offered no correction window and nothing at
all for the chief). The curated pages stay as the first, "key settings"
part of each wizard; :func:`build_all_settings_pages` then generates the
rest from the scenario itself, so every setting the template contains is
reachable, grouped by spacecraft and component (orbit, station-keeping,
phasing, sensors and actuators, ...).

A setting is addressed by its path in ``Scenario.to_dict()`` (a tuple of
attribute names, dict keys and list indices), which is also how the
scenario file stores it. Numeric vectors are offered one component at a
time. Text settings (names, the epoch, mode names) are not offered: they
need the full editor, which validates them in context. Nor are the parts
of a detailed 3D model (decision SM-8): 200 parts are 5000 numbers, which
took 11 s to show, and the 3D model editor shows what each one does.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from ..schema.scenario import ATMOSPHERE_DISPERSION_QUANTITIES, ATTRIBUTE_DISPERSION_QUANTITIES, Scenario
from ..thermal.generate import DETAILED_PARTS
from . import units


@dataclass(frozen=True)
class WizardField:
    """One spin-box on one wizard page. ``get``/``set`` close over
    whichever dataclass field(s) this knob actually represents -- some
    are a single ``SpacecraftConfig`` attribute, others (like '18's
    altitude, above) touch more than one field together so the Scenario
    never passes through an inconsistent intermediate state.
    """

    label: str
    help_text: str
    get: Callable[[Scenario], float]
    set: Callable[[Scenario, float], None]
    minimum: float
    maximum: float
    decimals: int = 3
    step: float = 1.0
    suffix: str = ""
    kind: str = "float"  # "float", "int" (whole number) or "bool" (a checkbox)
    help_inline: bool = True  # show a one-line hint beside the field (help_text is always the tooltip)
    group: str = ""  # sub-heading shown above this field when it differs from the previous field's
    # Consecutive fields with the same vector_key share one row (one box
    # per component, each prefixed by its ``component`` name).
    vector_key: str = ""
    component: str = ""
    # Short inline hint (at most _MAX_HINT_CHARS). Without one, help_text
    # itself is shown when it is that short, otherwise only the tooltip.
    hint: str = ""

    @property
    def inline_hint(self) -> str:
        if not self.help_inline:
            return ""
        if self.hint:
            return self.hint
        return self.help_text if len(self.help_text) <= _MAX_HINT_CHARS else ""


# Real user feedback: two- and three-line help paragraphs in small grey
# type beside each field were "cramped". Inline hints are one short line;
# the full explanation is the field's tooltip.
_MAX_HINT_CHARS = 60


@dataclass(frozen=True)
class WizardPageSpec:
    title: str
    intro: str
    fields: list[WizardField]

Path = tuple[str | int, ...]


@dataclass(frozen=True)
class SettingMeta:
    label: str
    suffix: str = ""
    help: str = ""


# Keyed by the setting's own name (the last path element). Units follow
# the schema's own field comments.
_META: dict[str, SettingMeta] = {
    # Orbit
    "semi_major_axis_km": SettingMeta("Semi-major axis", " km", "Measured from the central body's centre."),
    "eccentricity": SettingMeta("Eccentricity"),
    "inclination_deg": SettingMeta("Inclination", " deg"),
    "raan_deg": SettingMeta("Right ascension of the ascending node", " deg"),
    "arg_periapsis_deg": SettingMeta("Argument of periapsis", " deg"),
    "true_anomaly_deg": SettingMeta("True anomaly at epoch", " deg"),
    "mean_anomaly_deg": SettingMeta("Mean anomaly at epoch", " deg"),
    # Mass, environment
    "dry_mass_kg": SettingMeta("Dry mass", " kg"),
    "inertia_kg_m2": SettingMeta("Inertia", " kg*m^2", "Body-frame inertia tensor about the centre of mass."),
    "drag_area_m2": SettingMeta("Drag area", " m^2"),
    "drag_coeff": SettingMeta("Drag coefficient"),
    "srp_area_m2": SettingMeta("Solar radiation pressure area", " m^2"),
    "srp_coeff": SettingMeta("Solar radiation pressure coefficient"),
    # Facets (FacetConfig)
    "normal_b": SettingMeta("Outward normal", "", "Body-frame direction the facet faces (normalized)."),
    "location_b": SettingMeta("Centre of pressure", " m", "Where the facet's force acts, from the body origin."),
    "specular_coeff": SettingMeta("Specular reflection", "", "Fraction of sunlight reflected mirror-like."),
    "diffuse_coeff": SettingMeta("Diffuse reflection", "", "Fraction of sunlight reflected diffusely."),
    "enable_drag": SettingMeta("Atmospheric drag"),
    "enable_srp": SettingMeta("Solar radiation pressure"),
    "enable_gravity_gradient": SettingMeta("Gravity-gradient torque"),
    "sigma_bn_init": SettingMeta("Initial attitude (MRP)", "", "Modified Rodrigues parameters, body vs inertial."),
    "omega_bn_b_init_rad_s": SettingMeta("Initial body rate", " rad/s"),
    # Station-keeping
    "target_altitude_km": SettingMeta("Target altitude", " km"),
    "deadband_km": SettingMeta("Deadband", " km", "How far below the target altitude a reboost starts."),
    "thrust_n": SettingMeta("Thrust", " N"),
    "isp_s": SettingMeta("Specific impulse", " s"),
    "propellant_kg": SettingMeta("Propellant", " kg", "Shared with phasing burns on the same spacecraft."),
    "eclipse_sunlit_threshold": SettingMeta("Sunlit threshold", "", "Illumination fraction above which "
                                            "the thruster may fire (eclipse gating)."),
    "min_on_time_s": SettingMeta("Minimum thruster on-time", " s", "0 = an ideal thruster."),
    "eccentricity_neutral_burns": SettingMeta("Eccentricity-neutral burns", "", "Gate firings so an "
                                              "eclipse-interrupted reboost doesn't change the eccentricity."),
    # Phasing keeping
    "target_separation_km": SettingMeta("Target separation", " km", "Along-track distance ahead of the chief."),
    "reconfiguration_interval_days": SettingMeta("Reconfiguration interval", " days",
                                                 "Only used with more than one target separation."),
    "tolerance_fraction": SettingMeta("Tolerance (fraction of target)", "", "Error that triggers a correction."),
    "restore_tolerance_fraction": SettingMeta("Restore tolerance (fraction of target)", "",
                                              "How close counts as 'arrived'."),
    "correction_window_days": SettingMeta("Correction window", " days", "How long a correction takes: "
                                          "shorter is faster but uses more delta-V (roughly 1 / window)."),
    "max_drift_days": SettingMeta("Maximum drift time", " days"),
    "max_delta_semi_major_axis_km": SettingMeta("Maximum drift-orbit offset", " km"),
    # Momentum management, fuel tank, power, comms
    "hs_max": SettingMeta("Momentum dump threshold", " N*m*s"),
    "max_counter_value": SettingMeta("Dump cycle length (control steps)"),
    "thr_min_fire_time": SettingMeta("Minimum thruster firing time", " s"),
    "c_gain": SettingMeta("Momentum-management gain", " 1/s"),
    "wheel_speed_biases_rad_s": SettingMeta("Wheel speed bias", " rad/s"),
    "propellant_mass_kg": SettingMeta("Propellant mass", " kg"),
    "max_propellant_mass_kg": SettingMeta("Tank capacity", " kg"),
    "tank_position_b_m": SettingMeta("Tank position (body frame)", " m"),
    "battery_capacity_wh": SettingMeta("Battery capacity", " W*hr"),
    "battery_initial_soc": SettingMeta("Initial state of charge", "", "Fraction of capacity, 0-1."),
    "bus_idle_power_w": SettingMeta("Bus idle power", " W"),
    "panel_area_m2": SettingMeta("Solar panel area", " m^2"),
    "panel_efficiency": SettingMeta("Solar panel efficiency"),
    "panel_normal_b": SettingMeta("Solar panel normal (body frame)"),
    "antenna_boresight_b": SettingMeta("Antenna boresight (body frame)"),
    "comms_power_w": SettingMeta("Comms power", " W"),
    "antenna_beamwidth_deg": SettingMeta("Antenna beamwidth", " deg"),
    "data_rate_bps": SettingMeta("Data rate", " bit/s"),
    "frequency_hz": SettingMeta("Frequency", " Hz"),
    "implementation_loss_db": SettingMeta("Implementation loss", " dB"),
    "required_ebno_db": SettingMeta("Required Eb/N0", " dB"),
    "tx_antenna_gain_dbi": SettingMeta("Transmit antenna gain", " dBi"),
    "tx_power_w": SettingMeta("Transmit power", " W"),
    "antenna_front_to_back_db": SettingMeta("Antenna front-to-back ratio", " dB",
                                            "Patch pattern only: gain behind the ground plane, below the peak."),
    "antenna_gain_table": SettingMeta("Antenna gain table [deg, dBi]"),
    # Flexible solar arrays
    "span_m": SettingMeta("Span", " m", "Hinge to tip."),
    "width_m": SettingMeta("Width", " m", "Along the hinge."),
    "hinge_position_b": SettingMeta("Hinge position (body frame)", " m"),
    "deploy_direction_b": SettingMeta("Extends toward (body frame)"),
    "first_mode_hz": SettingMeta("First mode (hub held fixed)", " Hz"),
    "damping_ratio": SettingMeta("Damping ratio"),
    "initial_deflection_deg": SettingMeta("Initial deflection", " deg"),
    "initial_rate_deg_s": SettingMeta("Initial deflection rate", " deg/s"),
    "generates_power": SettingMeta("Generates power"),
    "drive": SettingMeta("Drive", "", "Sun tracking turns the array about the direction it extends toward, so its "
                         "cell side faces the Sun as well as one axis allows; with two axes it also tips the array "
                         "about its hinge line; fixed holds it at its initial angle."),
    "drive_max_rate_deg_s": SettingMeta("Drive max rate", " deg/s"),
    "drive_initial_angle_deg": SettingMeta("Drive initial angle", " deg", "About the direction the array extends "
                                           "toward, right hand."),
    "drive_min_angle_deg": SettingMeta("Drive end stop, low", " deg", "With the high one, the drive turns only "
                                       "between them; neither set: no end stops (a slip ring)."),
    "drive_max_angle_deg": SettingMeta("Drive end stop, high", " deg"),
    "drive_elevation_limit_deg": SettingMeta("Drive elevation limit", " deg", "Two axes: the farthest the drive "
                                             "tips the array about its hinge line."),
    "drive_initial_elevation_deg": SettingMeta("Drive initial elevation", " deg", "Two axes: the tip at the start."),
    "drive_power_w": SettingMeta("Drive power", " W", "Drawn from the battery while the drive tracks the Sun."),
    # Mounts on the 3D model (model analyses)
    "position_m": SettingMeta("Mount position (on its part)", " m"),
    "boresight": SettingMeta("Boresight (on its part)"),
    "field_of_view_deg": SettingMeta("Field of view", " deg", "The full cone angle."),
    "exclusion_sun_deg": SettingMeta("Sun exclusion angle", " deg"),
    "exclusion_earth_deg": SettingMeta("Earth exclusion angle", " deg"),
    "exclusion_moon_deg": SettingMeta("Moon exclusion angle", " deg"),
    "earth_atmosphere_km": SettingMeta("Bright atmosphere above the limb", " km"),
    "plume_half_angle_deg": SettingMeta("Plume half-angle", " deg"),
    "residual_dipole_a_m2": SettingMeta("Residual dipole", " A*m^2"),
    "samples": SettingMeta("Ray samples", " rays"),
    # Data handling
    "storage_capacity_gbit": SettingMeta("Memory capacity", " Gbit", "8 Gbit = 1 GB."),
    "transmitter_power_w": SettingMeta("Transmitter power draw", " W", "DC power while sending."),
    "power_w": SettingMeta("Power draw", " W"),
    "initial_data_gbit": SettingMeta("Data on board at the start", " Gbit"),
    # Attitude control
    "K": SettingMeta("Attitude gain K", " N*m"),  # mrpFeedback's control law (gui.spacecraft_editor)
    "P": SettingMeta("Rate gain P", " N*m*s"),
    "Ki": SettingMeta("Integral gain Ki", " 1/(N*m*s^2)", "Negative disables integral feedback."),
    "integral_limit": SettingMeta("Integral limit", " s", "The largest each element of the integral of sigma may reach."),
    "pHat_B": SettingMeta("Pointing axis (body frame)"),
    "sHatBdyCmd": SettingMeta("Commanded Sun direction (body frame)"),
    "sigma_R0N": SettingMeta("Reference attitude (MRP)"),
    "use_css_estimation": SettingMeta("Estimate Sun heading from coarse sun sensors"),
    # Device parameters not covered by the editor's own descriptions
    "Omega": SettingMeta("Initial wheel speed", " RPM"),
    "maxMomentum": SettingMeta("Maximum wheel momentum", " N*m*s"),
    "motor_thermal_ambient_temp_c": SettingMeta("Motor ambient temperature", " degC"),
    "initial_temp_c": SettingMeta("Initial temperature", " degC"),
    "mass_kg": SettingMeta("Mass", " kg"),
    "emissivity": SettingMeta("Emissivity"),
    "specific_heat_j_kg_k": SettingMeta("Specific heat", " J/(kg*K)"),
    "power_draw_w": SettingMeta("Power draw", " W"),
    "measurement_noise_std_c": SettingMeta("Measurement noise (1-sigma)", " degC"),
    # Ground stations
    "latitude_deg": SettingMeta("Latitude", " deg"),
    "longitude_deg": SettingMeta("Longitude", " deg"),
    "altitude_m": SettingMeta("Altitude", " m"),
    "min_elevation_deg": SettingMeta("Minimum elevation", " deg"),
    "rx_antenna_gain_dbi": SettingMeta("Receive antenna gain", " dBi"),
    "system_noise_temp_k": SettingMeta("System noise temperature", " K"),
    # Mission sequence
    "delta_v_m_s": SettingMeta("Delta-V", " m/s"),
    "duration_days": SettingMeta("Duration", " days"),
    "max_distance_target_m": SettingMeta("Arrival tolerance", " m"),
    "min_orbit_radius_m": SettingMeta("Minimum orbit radius", " m"),
    "target_position_m": SettingMeta("Target position", " m"),
    "time_of_flight_s": SettingMeta("Time of flight", " s"),
    # Monte Carlo, environment, simulation
    "mean": SettingMeta("Mean"),
    "std_deviation": SettingMeta("Standard deviation"),
    "bounds": SettingMeta("Bounds"),
    "enabled": SettingMeta("Enabled"),
    "num_runs": SettingMeta("Number of runs"),
    "thread_count": SettingMeta("Parallel threads"),
    "verbose": SettingMeta("Verbose output"),
    "central_body_degree": SettingMeta("Spherical-harmonics degree", "", "0 = point-mass gravity."),
    "dynamics_task_rate_s": SettingMeta("Integration time step", " s", "Too coarse a step can make the "
                                        "dynamics diverge (NaN); keep the template's value unless you know why."),
}

# Optional per-spacecraft blocks, in page order.
_BLOCK_TITLES = {
    "station_keeping": "station-keeping",
    "phasing_keeping": "phasing keeping",
    "constant_thrust": "constant thrust",
    "momentum_dumping": "momentum dumping",
    "magnetic_momentum_management": "magnetic momentum management",
    "fuel_tank": "fuel tank",
    "power": "power",
    "comms_pointing": "comms pointing",
    "rf_link": "RF link",
    "data_handling": "data handling",
}
_ATTITUDE_KEYS = {"fsw_params", "control_params", "control_design", "sigma_bn_init", "omega_bn_b_init_rad_s"}
_SKIPPED_TOP_LEVEL = {"schema_version"}


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _leaf_settings(obj, path: Path = ()) -> list[tuple[Path, object]]:
    """Every numeric or bool leaf under ``obj`` (an ``asdict`` tree), with
    numeric vectors expanded into one entry per component."""
    out: list[tuple[Path, object]] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if not path and key in _SKIPPED_TOP_LEVEL:
                continue
            out.extend(_leaf_settings(value, path + (key,)))
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            out.extend(_leaf_settings(value, path + (index,)))
    elif isinstance(obj, bool) or _is_number(obj):
        out.append((path, obj))
    return out


def detailed_model_parts(craft) -> int:
    """How many parts the 3D model of ``craft`` has, when it is a detailed
    one (more than ``DETAILED_PARTS``); 0 for a simple model or none. The
    wizard leaves the parts of a detailed model to the 3D model editor."""
    parts = len(craft.model.parts) if craft.model is not None else 0
    return parts if parts > DETAILED_PARTS else 0


def _offered_settings(scenario: Scenario) -> list[tuple[Path, object]]:
    """The settings a wizard offers: all but the parts of a detailed 3D model."""
    data = scenario.to_dict()
    for craft, values in zip(scenario.spacecraft, data["spacecraft"], strict=True):
        if detailed_model_parts(craft):
            values["model"]["parts"] = []
    return _leaf_settings(data)


def setting_paths(scenario: Scenario) -> list[Path]:
    """Every adjustable numeric/bool setting that a wizard offers for ``scenario``."""
    return [path for path, _ in _offered_settings(scenario)]


def get_setting(scenario: Scenario, path: Path):
    obj = scenario
    for key in path:
        obj = obj[key] if isinstance(obj, (dict, list)) else getattr(obj, key)
    return obj


def set_setting(scenario: Scenario, path: Path, value) -> None:
    obj = get_setting(scenario, path[:-1])
    key = path[-1]
    if isinstance(obj, (dict, list)):
        obj[key] = value
    else:
        setattr(obj, key, value)


def name_is_inertia(path: Path) -> bool:
    return _setting_name(path) == "inertia_kg_m2"


def _setting_name(path: Path) -> str:
    """The setting's own name: the last string element (a vector
    component's name is its vector's)."""
    return next(key for key in reversed(path) if isinstance(key, str))


def _component(path: Path, scenario: Scenario) -> tuple[str, bool]:
    """(component name, shares a row with its siblings) for a numeric
    vector component, ('', False) for a scalar: 'x'/'y'/'z' for a
    3-vector (one row), 'Ixy' etc. for an inertia tensor, '[2]' otherwise."""
    if not isinstance(path[-1], int):
        return "", False
    vector = get_setting(scenario, path[:-1])
    if not isinstance(vector, list) or not all(_is_number(v) for v in vector):
        return "", False
    index = path[-1]
    if _setting_name(path) == "inertia_kg_m2" and len(vector) == 9:
        return f"I{'xyz'[index // 3]}{'xyz'[index % 3]}", True
    if len(vector) == 3:
        return "xyz"[index], True
    return f"[{index + 1}]", False


def _device_param_label(kind: str, key: str) -> tuple[str, str]:
    """(label, help) for a sensor/actuator params key, preferring the
    editor's own per-kind description."""
    from .sensor_actuator_editor import _KIND_PARAM_SPECS

    meta = _META.get(key)
    for spec in _KIND_PARAM_SPECS.get(kind, []):
        if spec.key == key:
            if meta:
                return meta.label, meta.suffix, spec.help_text
            # "spin-axis direction, body frame, unit vector [-] – ..." ->
            # label "Spin-axis direction", no unit; "max wheel speed [RPM]" ->
            # "Max wheel speed", " RPM".
            first = re.split(" (?:–|--) ", spec.help_text, maxsplit=1)[0]
            unit = first[first.rfind("[") + 1:first.rfind("]")] if "[" in first else ""
            short = first.split("[")[0].split(",")[0].strip()
            return short[:1].upper() + short[1:], ("" if unit in ("", "-") else f" {unit}"), spec.help_text
    return (meta.label if meta else key), (meta.suffix if meta else ""), (meta.help if meta else "")


_MASS_PAGE = "mass & environment"  # the page of a spacecraft's settings with no page of their own


def _page_and_label(path: Path, scenario: Scenario) -> tuple[str, str, str, str, str]:
    """(page title, group sub-heading, field label, unit suffix, help) for
    one setting. A spacecraft's page titles are "<spacecraft>: <section>"."""
    name = _setting_name(path)
    meta = _META.get(name) or _meta_from_name(name)
    label, suffix, help_text = meta.label, meta.suffix, meta.help
    group = ""
    head = path[0]
    if head == "spacecraft":
        craft = scenario.spacecraft[path[1]]
        part = path[2]
        if part == "orbit":
            page = f"{craft.name}: orbit"
        elif part in ("sensors", "actuators"):
            device = getattr(craft, part)[path[3]]
            label, suffix, help_text = _device_param_label(device.kind, name)
            group = f"{device.name} ({device.kind.replace('_', ' ')})"
            page = f"{craft.name}: sensors & actuators"
        elif part == "facets":
            facet = craft.facets[path[3]]
            group = facet.name
            if name == "area_m2":
                label, suffix = "Area", " m^2"
            page = f"{craft.name}: surface facets"
        elif part == "solar_arrays":
            group = craft.solar_arrays[path[3]].name
            page = f"{craft.name}: solar arrays"
        elif part == "data_handling" and len(path) > 4 and path[3] == "instruments":
            group = craft.data_handling.instruments[path[4]].name
            page = f"{craft.name}: data handling"
        elif part in _ATTITUDE_KEYS:
            page = f"{craft.name}: attitude"
        elif part in _BLOCK_TITLES:
            page = f"{craft.name}: {_BLOCK_TITLES[part]}"
        else:
            page = f"{craft.name}: {_MASS_PAGE}"
    elif head == "ground_stations":
        page = "Ground stations"
        group = scenario.ground_stations[path[1]].name
    elif head == "mission_sequence":
        page = "Mission sequence"
        command_path = path[:max(i for i, key in enumerate(path) if key == "params")]
        command = get_setting(scenario, command_path) if "params" in path else None
        if command is not None:
            group = command.label or command.kind
    elif head == "monte_carlo":
        page = "Monte Carlo"
        if len(path) > 2 and path[1] == "dispersions":
            dispersion = scenario.monte_carlo.dispersions[path[2]]
            quantity = _DISPERSION_TITLES.get(dispersion.quantity, dispersion.quantity.replace("_", " "))
            group = f"Dispersion: {_dispersion_owner(dispersion)} {quantity}"
    else:
        page = "Environment & simulation"
    return page, group, label, units.suffix(suffix) if suffix.strip() else "", help_text


def _dispersion_owner(dispersion) -> str:
    """What a dispersion's group heading names: its spacecraft, the
    atmosphere, or a module attribute by its target (decision MCA-1)."""
    if dispersion.quantity in ATTRIBUTE_DISPERSION_QUANTITIES:
        return dispersion.target
    return "atmosphere" if dispersion.quantity in ATMOSPHERE_DISPERSION_QUANTITIES else dispersion.spacecraft


# A dispersion's quantity as its group heading says it (UI audit B4: labels, not identifiers).
_DISPERSION_TITLES = {"dry_mass_kg": "dry mass", "attitude_sigma_bn": "starting attitude",
                      "orbit_elements": "orbit elements", "inertia_kg_m2": "inertia",
                      "angular_rate_bn_b": "starting body rate", "drag_coeff": "drag coefficient",
                      "srp_coeff": "SRP coefficient", "density_scale": "density scale",
                      "burn_magnitude_error": "burn magnitude error", "burn_direction_error": "burn direction error",
                      "thruster_force_error": "thruster force error", "thruster_misalignment": "thruster misalignment",
                      "wheel_coulomb_friction": "wheel friction", "wheel_torque_bias": "wheel torque bias",
                      "propellant_mass_kg": "propellant load", "center_of_mass_b_m": "centre of mass"}


# The unit tokens a schema field name ends with ("record_interval_s"), and
# the unit each one is, longest first (M4a: such a name became the label
# "Record interval s").
_NAME_UNITS = (("_kg_m2", "kg*m^2"), ("_m2", "m^2"), ("_km_s", "km/s"), ("_m_s", "m/s"), ("_km", "km"),
               ("_deg", "deg"), ("_kg", "kg"), ("_wh", "W*hr"), ("_w", "W"), ("_s", "s"), ("_m", "m"),
               ("_days", "days"), ("_hours", "h"), ("_n", "N"), ("_db", "dB"), ("_hz", "Hz"))


def _meta_from_name(name: str) -> SettingMeta:
    """A label and unit for a setting with no entry in ``_META``, from its
    field name: "record_interval_s" is "Record interval", in s."""
    for token, unit in _NAME_UNITS:
        if name.endswith(token) and len(name) > len(token):
            return SettingMeta(name[:-len(token)].replace("_", " ").capitalize(), f" {unit}")
    return SettingMeta(name.replace("_", " ").capitalize())


def build_all_settings_pages(scenario: Scenario, exclude=frozenset()):
    """Wizard pages covering every setting of ``scenario`` not in
    ``exclude`` (paths already offered by a curated page), in scenario
    order: each spacecraft's pages, then ground stations, mission
    sequence, Monte Carlo and the environment/simulation settings."""
    pages: dict[str, list[WizardField]] = {}
    for path, value in _offered_settings(scenario):
        if path in exclude or path[:-1] in exclude:
            continue
        page, group, label, suffix, help_text = _page_and_label(path, scenario)
        component, shares_row = _component(path, scenario)
        if component and not shares_row:
            label = f"{label} {component}"
        row_key = repr(path[:-1])
        if shares_row and name_is_inertia(path):  # a 3x3 tensor: one row per tensor row
            row_key += str(path[-1] // 3)
            label = f"{label} ({'xyz'[path[-1] // 3]} row)"
        kind = "bool" if isinstance(value, bool) else ("int" if isinstance(value, int) else "float")
        tooltip = (help_text + "\n\n" if help_text else "") + "Scenario setting: " + ".".join(
            f"[{key}]" if isinstance(key, int) else key for key in path).replace(".[", "[")
        pages.setdefault(page, []).append(WizardField(
            label, tooltip,
            (lambda s, p=path: get_setting(s, p)),
            (lambda s, v, p=path: set_setting(s, p, v)),
            -1.0e15, 1.0e15, decimals=0 if kind == "int" else 3, step=1.0, suffix=suffix, kind=kind,
            help_inline=False, group=group,
            vector_key=row_key if shares_row else "", component=component if shares_row else "",
        ))
    def rank(title: str) -> int:  # spacecraft first, then the scenario-wide sections
        for order, prefix in enumerate(("Ground stations", "Mission sequence", "Monte Carlo",
                                        "Environment & simulation"), start=1):
            if title == prefix:
                return order
        return 0

    titles = sorted(pages, key=rank)  # stable: scenario order within each rank
    left_out = {f"{craft.name}: {_MASS_PAGE}": f"The 3D model has {count} parts. Change them in the 3D model editor."
                for craft in scenario.spacecraft if (count := detailed_model_parts(craft))}
    return [WizardPageSpec(title=title, intro=left_out.get(title, ""), fields=pages[title]) for title in titles]
