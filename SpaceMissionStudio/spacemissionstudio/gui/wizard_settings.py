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
    # Names that no rule turns into a label (_meta_from_name)
    "on_c": SettingMeta("Switches on below", " degC"),
    "off_c": SettingMeta("Switches off above", " degC"),
    "operating_c": SettingMeta("Operating range", " degC"),
    "survival_c": SettingMeta("Survival range", " degC"),
    "max_contact_s_per_day": SettingMeta("Maximum contact per day", " s"),
    "density_per_mkm2": SettingMeta("Transmitters per million km²"),
    "radiance_w_m2_sr_um": SettingMeta("Radiance", " W/(m²·sr·µm)"),
    "process_noise_mps2_per_sqrt_hz": SettingMeta("Process noise", " m/s²/√Hz"),
    "terminal_g_t_db_k": SettingMeta("Terminal G/T", " dB/K"),
    "sky_mag_arcsec2": SettingMeta("Sky brightness", " mag/arcsec²"),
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
    "geo_station_keeping": "GEO station-keeping",
    "propellant_budget": "propellant budget",
    "roe_formation": "ROE formation",
    "navigation_error": "navigation error",
    "optical_navigation": "optical navigation",
    "landmark_navigation": "landmark navigation",
    "detumble": "detumble",
    "flight_software": "flight software",
    "cfs": "NASA cFS",
    "hinged_segments": "moving segments",
    "sliding_segments": "moving segments",
    "thermal": "thermal model",
    "budgets": "budgets",
    "model_analyses": "model analyses",
}
# The scenario's sections with a page of their own, in page order (LK-5).
_SECTION_TITLES = {"links": "Links", "dockings": "Docking", "contact_studies": "Contact", "payloads": "Payloads",
                   "operations": "Operations"}
# What the 3D model editor holds one of for each part, group or joint of a model: a detailed model's stay there.
_MODEL_LISTS = ("parts", "groups", "joints", "face_properties", "equipment")
_ATTITUDE_KEYS = {"fsw_params", "control_params", "control_design", "sigma_bn_init", "omega_bn_b_init_rad_s"}
_SKIPPED_NAMES = {"schema_version", "version"}  # the version of a file's or a section's format: not a setting


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _leaf_settings(obj, path: Path = ()) -> list[tuple[Path, object]]:
    """Every numeric or bool leaf under ``obj`` (an ``asdict`` tree), with
    numeric vectors expanded into one entry per component."""
    out: list[tuple[Path, object]] = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in _SKIPPED_NAMES:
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
    wizard leaves the parts of a detailed model, and what belongs to
    them, to the 3D model editor."""
    parts = len(craft.model.parts) if craft.model is not None else 0
    return parts if parts > DETAILED_PARTS else 0


def _offered_settings(scenario: Scenario) -> list[tuple[Path, object]]:
    """The settings a wizard offers: all but the parts of a detailed 3D model."""
    data = scenario.to_dict()
    for craft, values in zip(scenario.spacecraft, data["spacecraft"], strict=True):
        if detailed_model_parts(craft):
            values["model"].update({name: [] for name in _MODEL_LISTS if name in values["model"]})
            if craft.model.apply_facets:
                values["facets"] = []  # the faces of those parts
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
        else:
            page = f"{craft.name}: {_BLOCK_TITLES.get(part, _MASS_PAGE)}"
            group = _element_names(path, scenario)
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
    elif head in _SECTION_TITLES:
        page = _SECTION_TITLES[head]
        group = _element_names(path, scenario)
    else:
        page = "Environment & simulation"
    return page, group, label, units.suffix(suffix) if suffix.strip() else "", help_text


def _element_names(path: Path, scenario: Scenario) -> str:
    """The heading over the settings of one element of a list ("node
    battery"): without it, the same label stood there once for each
    element, and nothing said whose it was (LK-5). "" outside a list."""
    names = []
    for end, key in enumerate(path):
        # An element of a vector has no name; a spacecraft's own name is its page's.
        if not isinstance(key, int) or end == len(path) - 1 or path[:end] == ("spacecraft",):
            continue
        element = get_setting(scenario, path[:end + 1])
        if isinstance(element, (list, int, float)):
            continue
        read = element.get if isinstance(element, dict) else lambda name, element=element: getattr(element, name, None)
        kind = _singular(_setting_name(path[:end]))
        named = next((name for field in ("name", "label", "kind") if isinstance(name := read(field), str) and name), "")
        names.append(named if named and kind == "item" else f"{kind[:1].upper()}{kind[1:]} {named or key + 1}")
    return ", ".join(names)


def _singular(plural: str) -> str:
    """"heat_pipes" as "heat pipe", "contact_studies" as "contact study"."""
    words = plural.replace("_", " ")
    if words.endswith("ies"):
        return words[:-3] + "y"
    return words[:-1] if words.endswith("s") else words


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
# the unit each one is (M4a: such a name became the label "Record interval
# s"). The longest that fits is the one: "rate_deg_s" is deg/s, not s.
_NAME_UNITS = {
    "a_m2": "A*m^2", "arcsec": "arcsec", "arcsec_s": "arcsec/s", "c": "degC", "cm": "cm", "db": "dB", "dbi": "dBi",
    "db_k": "dB/K", "days": "days", "day": "day", "deg": "deg", "deg_s": "deg/s", "deg_s2": "deg/s^2", "e": "e-",
    "e_s": "e-/s", "gbit": "Gbit", "ghz": "GHz", "hours": "h", "hz": "Hz", "j_c": "J/degC", "j_k": "J/K",
    "j_kg_k": "J/(kg*K)", "k": "K", "kbps": "kbit/s", "kg": "kg", "kg_m2": "kg*m^2", "khz": "kHz", "km": "km",
    "km_s": "km/s", "m": "m", "m2": "m^2", "m_s": "m/s", "m_s2": "m/s^2", "mbps": "Mbit/s", "mhz": "MHz", "mk": "mK",
    "mm": "mm", "mps": "m/s", "ms": "ms", "n": "N", "n_m": "N/m", "nm": "nm", "ns": "ns", "ps": "ps", "px": "px",
    "rad_s": "rad/s", "s": "s", "tesla": "T", "uj": "µJ", "um": "µm", "urad": "µrad", "us": "µs", "w": "W",
    "w_c": "degC/W", "w_k": "W/K", "w_m2_k": "W/(m^2*K)", "w_m_k": "W/(m*K)", "wh": "W*hr", "years": "years",
}
# The words of a field name as a label spells them (LK-5: "Fov", "Min soc").
_NAME_WORDS = {
    "min": "minimum", "max": "maximum", "std": "standard deviation", "fov": "field of view", "arg": "argument",
    "sma": "semi-major axis", "raan": "RAAN", "mli": "MLI", "soc": "state of charge", "gps": "GPS", "prf": "PRF",
    "netd": "NETD", "mrp": "MRP", "snr": "SNR", "tdi": "TDI", "roe": "ROE", "rx": "receive", "tx": "transmit",
    "galileo": "Galileo", "glonass": "GLONASS", "beidou": "BeiDou", "delta v": "delta-V", "mean oe": "mean-element",
    "sun": "Sun", "center": "centre", "ref": "reference",
}


def _meta_from_name(name: str) -> SettingMeta:
    """A label and unit for a setting with no entry in ``_META``, from its
    field name: "record_interval_s" is "Record interval", in s, and
    "axis_b" is "Axis (body frame)"."""
    words, unit = name.split("_"), ""
    for start in range(1, len(words)):  # the longest unit first
        token = "_".join(words[start:])
        if token in _NAME_UNITS:
            words, unit = words[:start], f" {_NAME_UNITS[token]}"
            break
    body = len(words) > 1 and words[-1] in ("b", "B")
    label = " ".join(words[:-1] if body else words)
    for word, spelled in _NAME_WORDS.items():
        label = re.sub(rf"\b{word}\b", spelled, label)
    return SettingMeta(label[:1].upper() + label[1:] + (" (body frame)" if body else ""), unit)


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
        for order, prefix in enumerate(("Ground stations", *_SECTION_TITLES.values(), "Mission sequence", "Monte Carlo",
                                        "Environment & simulation"), start=1):
            if title == prefix:
                return order
        return 0

    titles = sorted(pages, key=rank)  # stable: scenario order within each rank
    left_out = {f"{craft.name}: {_MASS_PAGE}": f"The 3D model has {count} parts. Change them in the 3D model editor."
                for craft in scenario.spacecraft if (count := detailed_model_parts(craft))}
    return [WizardPageSpec(title=title, intro=left_out.get(title, ""), fields=pages[title]) for title in titles]
