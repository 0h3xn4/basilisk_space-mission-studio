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

"""Display metadata for every named :class:`engine.results.TimeSeries`
this app is known to produce -- which title/axis label/unit/per-column
names to show it with, and the unit-conversion factor to apply for
DISPLAY only (never for CSV/report export, which always stays in the
series' own raw SI units -- see each call site's own docstring).

Extracted (design-philosophy roadmap item S2, ``docs/ux_roadmap.md``)
out of ``gui/results_widget.py`` so that every view of a series --
``gui/results_widget.py`` and ``gui/mission_output_widget.py`` today --
shares one copy of "what does this series mean and what unit should it
show in", instead of separate copies that could drift apart
(``docs/ux_audit.md``). An HTML report generator was planned to use it
too; none exists yet. This module imports no Qt/Plotly/Basilisk -- only
:class:`engine.results.TimeSeries` -- so a Qt-free caller can depend on
it.

:func:`categorize` is the one public entry point most callers need;
:func:`legacy_display` is its documented fallback for anything
uncategorized. :func:`parse_access_pair` is also exported separately
since ``gui/results_widget.py``'s own access-timeline view (roadmap
item M5) needs the raw ``(station, spacecraft, field)`` tuple, not a
display object.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, replace

import numpy as np

from .engine.results import QUATERNION_COLUMNS, QUATERNION_LABELS, TimeSeries

_RAD2DEG = 180.0 / math.pi
_RAD_S_TO_RPM = 30.0 / math.pi  # [RPM per rad/s]

# "x"/"y"/"z" columns mean the same thing (an inertial-frame or body-frame
# vector component) everywhere they appear in this app's own series
# (position/velocity/body-rate/sun-heading/torque -- see engine.service),
# so every vector-column series below reuses this one label map.
_XYZ_LABELS = {"x": "X", "y": "Y", "z": "Z"}


@dataclass(frozen=True)
class SeriesDisplay:
    """Everything a renderer (a Plotly figure in the GUI, or a report
    table/plot) needs to show one named series descriptively, beyond
    what the bare :class:`TimeSeries` itself already carries -- see
    :func:`categorize`'s own docstring for where these come from.
    ``factor`` multiplies ``series.data`` for display only -- CSV/report
    export never sees it, matching this project's "display choices are
    plot-only" policy. ``standalone_title`` is set for a category
    (access-window/link-margin series) whose own title already names
    every identifying detail -- everything else gets the owning
    spacecraft's name (the series name's own first dotted segment)
    prefixed automatically by the caller. ``wrap_period`` (in display
    units, e.g. 360 for an angle in [0, 360) deg) marks a series that
    wraps around, so a plot breaks its line at each wrap instead of
    drawing a false vertical jump; its axis title gives the range
    (:func:`range_note`). ``unwraps`` marks a wrapping angle that drifts
    slowly (RAAN, argument of periapsis): a plot draws it unwrapped, as
    one continuous line, when it can (:func:`unwrapped`). An anomaly
    never is: unwrapped it would climb by a turn every orbit. ``order``
    is the order a view shows the columns in where that is not the
    recorded one (:func:`column_order`).
    """

    title: str
    y_label: str
    unit: str
    factor: float = 1.0
    columns: dict[str, str] | None = None
    standalone_title: bool = False
    wrap_period: float | None = None
    unwraps: bool = False
    order: tuple[str, ...] | None = None


def column_order(series: TimeSeries, display: SeriesDisplay) -> list[int]:
    """The indices of ``series``'s columns in the order a view shows them:
    as recorded, or as ``display.order`` says (a quaternion's scalar part
    last). Only the view: files keep the recorded order."""
    if display.order is None or sorted(display.order) != sorted(series.columns):
        return list(range(len(series.columns)))
    return [list(series.columns).index(column) for column in display.order]


# A slowly drifting angle is drawn unwrapped (one continuous line) only
# when no step between neighbouring samples comes near half a turn: then
# the direction of every step is certain. A noisy one (the ill-defined
# argument of periapsis of a near-circular orbit) keeps its [0, period)
# range and its line breaks at each wrap (HF-09, decision F11-9).
_UNWRAP_MAX_STEP_SHARE = 0.25


def unwrapped(values, period: float):
    """``values`` (one column of a wrapping angle, in display units)
    unwrapped into one continuous line, the first sample unchanged; None
    when a step between samples is a quarter ``period`` or more (the
    angle is too fast or too noisy to unwrap without guessing). For
    display only: the series itself keeps its [0, period) values."""
    data = np.asarray(values, dtype=float)
    finite = data[np.isfinite(data)]
    if finite.size < 2:
        return None
    steps = np.diff(finite)
    shortest = (steps + period / 2.0) % period - period / 2.0
    if np.any(np.abs(shortest) >= _UNWRAP_MAX_STEP_SHARE * period):
        return None
    out = data.copy()
    mask = np.isfinite(data)
    out[mask] = np.unwrap(finite, period=period)
    return out


def _period_text(period: float) -> str:
    if math.isclose(period, 2.0 * math.pi, rel_tol=1e-9):
        return "2π"
    return f"{period:g}"


def range_note(period: float, is_unwrapped: bool) -> str:
    """What a wrapping angle's value axis title says about its range:
    "(0 to 360)" for values kept in [0, 360), "(unwrapped, read modulo
    360)" for a line drawn past 360 or below 0 (HF-09)."""
    if is_unwrapped:
        return f"(unwrapped, read modulo {_period_text(period)})"
    return f"(0 to {_period_text(period)})"


def _believed_display(name: str) -> SeriesDisplay | None:
    """What the flight software believes, beside the truth (42 review I42-19)."""
    if name.endswith(".navigation_error.believed_attitude_sigma_BN"):
        return SeriesDisplay("Believed Attitude (Navigation, MRP)", "MRP component", "-")
    if name.endswith(".navigation_error.believed_sun_heading_body"):
        return SeriesDisplay("Believed Sun Heading (Navigation, Body Frame)", "Unit vector component", "-", 1.0,
                             dict(_XYZ_LABELS))
    return None


# The series of a spacecraft's battery and of its bus load (engine.service).
_POWER_ENDINGS = (".battery_charge", ".battery_net_power", ".power.bus_load", ".power.mode")


def _power_display(name: str) -> SeriesDisplay:
    """The display of a series that ends in one of :data:`_POWER_ENDINGS`."""
    if name.endswith(".battery_charge"):
        return SeriesDisplay("Battery State of Charge", "Charge", "W*hr", 1.0, {"charge": "Charge"})
    if name.endswith(".battery_net_power"):
        return SeriesDisplay("Battery Net Power", "Net power", "W", 1.0, {"net_power": "Net power"})
    if name.endswith(".power.bus_load"):
        return SeriesDisplay("Bus Load (Power Modes)", "Bus load", "W", 1.0, {"bus_load": "Bus load"})
    return SeriesDisplay("System Mode (0 the first of the budget)", "Mode", "-", 1.0, {"mode": "System mode"})


def _ephemeris_display(name: str) -> SeriesDisplay | None:
    """The position and the rotation matrix of the Sun, the Moon or a
    planet: named by the body, not by a spacecraft."""
    if not name.startswith("ephemeris."):
        return None
    body, _sep, leaf = name.partition(".")[2].rpartition(".")
    if leaf == "position_N":
        return SeriesDisplay(f"{body.capitalize()} Inertial Position (EME2000)", "Position", "m", 1.0,
                             dict(_XYZ_LABELS), standalone_title=True)
    if leaf == "dcm_PN":
        return SeriesDisplay(f"{body.capitalize()} Rotation Matrix (EME2000 to Body-Fixed)", "Matrix element",
                             "-", standalone_title=True)
    return None


def _vector_display(name: str) -> SeriesDisplay | None:
    """State-vector and attitude/actuator vector series -- every one of
    these already has ("x","y","z") or equivalent columns in
    ``engine.service``. Position and velocity display in m and m/s in
    both Plot units choices, by the owner's rule ("state vector elements
    shall be displayed in meters for position and m/s for velocity"; a
    reversal of an earlier blanket km rule, see :func:`legacy_display`).
    In the display units (Settings > Appearance > Plot units) a body rate
    shows in deg/s and a wheel speed in RPM, the unit of the wheel's own
    fields (UI audit B10); "As recorded" shows them in rad/s
    (:func:`shown`). Torque and the other series keep Basilisk's units.
    """
    if name.endswith(".position_N"):
        return SeriesDisplay("Inertial Position (EME2000)", "Position", "m", 1.0, dict(_XYZ_LABELS))
    if name.endswith(".velocity_N"):
        return SeriesDisplay("Inertial Velocity (EME2000)", "Velocity", "m/s", 1.0, dict(_XYZ_LABELS))
    if name.endswith(".position_P"):
        return SeriesDisplay("Position in the Small Body's Frame", "Position", "km", 1e-3, dict(_XYZ_LABELS))
    if name.endswith(".small_body.distance"):
        return SeriesDisplay("Distance from the Small Body's Centre", "Distance", "km", 1e-3, {"r": "Distance"})
    if name.endswith(".attitude_sigma_BN"):
        return SeriesDisplay("Attitude (MRP, Body to Inertial)", "MRP component", "-")
    if name.endswith(".body_rate_omega_BN_B"):
        return SeriesDisplay("Body Angular Rate", "Angular rate", "deg/s", _RAD2DEG, dict(_XYZ_LABELS))
    if name.endswith(".sun_heading_body"):
        return SeriesDisplay("Sun Heading (Body Frame)", "Unit vector component", "-", 1.0, dict(_XYZ_LABELS))
    navigation = re.search(r"\.navigation_error\.(attitude|rate|sun_heading|position|velocity)$", name)
    if navigation is not None:
        part = navigation.group(1)
        title, label, unit = {"attitude": ("Navigation Error: Attitude", "Attitude error", "deg"),
                              "rate": ("Navigation Error: Body Rate", "Rate error", "deg/s"),
                              "sun_heading": ("Navigation Error: Sun Heading", "Sun heading error", "deg"),
                              "position": ("Navigation Error: Position", "Position error", "m"),
                              "velocity": ("Navigation Error: Velocity", "Velocity error", "m/s")}[part]
        return SeriesDisplay(title, label, unit, 1.0, {part: "Navigated - true"})
    if name.endswith(".sun_heading_body_estimated"):
        return SeriesDisplay("Sun Heading Estimate (CSS, Body Frame)", "Unit vector component", "-", 1.0,
                              dict(_XYZ_LABELS))
    if name.endswith(".control_torque"):
        return SeriesDisplay("Commanded Control Torque", "Torque", "N*m", 1.0, dict(_XYZ_LABELS))
    if name.endswith(".rw_speeds"):
        return SeriesDisplay("Reaction Wheel Speeds", "Wheel speed", "RPM", _RAD_S_TO_RPM)
    if name.endswith(".thruster_on_time"):
        return SeriesDisplay("Thruster On-Times", "Commanded on-time", "s")
    if name.endswith(".fuel_mass_remaining"):
        return SeriesDisplay("Fuel Tank Remaining Mass", "Propellant mass", "kg", 1.0,
                              {"fuel_mass_remaining": "Remaining"})
    if name.endswith(".mtb_dipole_commanded"):
        return SeriesDisplay("Magnetic Torque Rod Commanded Dipole", "Dipole moment", "A*m^2")
    if name.endswith(_POWER_ENDINGS):
        return _power_display(name)
    if name.endswith(".eclipse.illumination_factor"):
        return SeriesDisplay("Sunlight (Eclipse)", "Fraction of full Sun", "-", 1.0,
                              {"illumination_factor": "Sunlight"})
    return None


# A vector series shown in another frame than it is recorded in (engine.plot_frames.in_plot_frame, slices
# TR-R4-17..19): its name ends in _ECEF or _RTN in place of _N.
_RTN_LABELS = {"r": "Radial (R)", "t": "Along-track (T)", "n": "Normal (N)"}
_FRAME_VIEW_TITLES = {  # leaf without the frame suffix -> (title, axis label, unit)
    "position": ("Position", "Position", "m"),
    "velocity": ("Velocity", "Velocity", "m/s"),
    "delta_v": ("Impulsive Burn Delta-V", "Delta-V", "m/s"),
    "position_at_burn": ("Position at Each Burn", "Position", "m"),
    "velocity_before_burn": ("Velocity Before Each Burn", "Velocity", "m/s"),
}


def _frame_view_display(name: str) -> SeriesDisplay | None:
    """A state vector in the Earth-fixed frame (``..._ECEF``) or in the
    orbit frame (``..._RTN``). Units as the recorded vector's display."""
    leaf = name.rsplit(".", 1)[-1]
    for suffix, frame_title, labels in (("_ECEF", "Earth-fixed (ECEF)", _XYZ_LABELS),
                                        ("_RTN", "Orbit Frame (RTN)", _RTN_LABELS)):
        if leaf.endswith(suffix) and leaf[:-len(suffix)] in _FRAME_VIEW_TITLES:
            title, label, unit = _FRAME_VIEW_TITLES[leaf[:-len(suffix)]]
            if name.startswith("ephemeris."):
                title = f"{name.split('.')[1].capitalize()} Position"
            elif ".station." in name:
                title = "Station Position"
            return SeriesDisplay(f"{title}, {frame_title}", label, unit, 1.0, dict(labels),
                                 standalone_title=name.startswith("ephemeris."))
    return None


def _libration_display(name: str) -> SeriesDisplay | None:
    """A libration-point orbit's rotating-frame series (engine.libration_series), in km."""
    if name.endswith(".libration.position_R"):
        return SeriesDisplay("Position from the Libration Point (Rotating Frame)", "Position", "km", 1e-3,
                             dict(_XYZ_LABELS))
    if name.endswith(".libration.distance"):
        return SeriesDisplay("Distance from the Libration Point", "Distance", "km", 1e-3,
                             {"distance": "Distance"})
    return None


def _earth_radiation_display(name: str) -> SeriesDisplay | None:
    """The Earth's albedo and infrared on the spacecraft
    (engine.earth_radiation_pressure): the fluxes and the force."""
    if name.endswith(".earth_radiation.flux"):
        return SeriesDisplay("Earth Albedo and Infrared Flux", "Flux", "W/m^2",
                             columns={"albedo": "Albedo", "infrared": "Infrared"})
    if name.endswith(".earth_radiation.force_N"):
        return SeriesDisplay("Earth Radiation Pressure Force (EME2000)", "Force", "N", 1.0, dict(_XYZ_LABELS))
    return None


def _orbit_element_display(name: str) -> SeriesDisplay | None:
    """The 6 osculating + 6 mean (first-order-J2) Keplerian element
    series ``engine.service._extract_results`` produces --
    ``.orbit_elements.*`` (per-sample ``orbitalMotion.rv2elem``) and
    ``.orbit_elements_mean.*`` (Basilisk's own ``orbitalMotion.clMeanOscMap``,
    osc -> mean, the same analytic J2 short-period-removal its
    ``meanOEFeedback`` FSW module uses).

    Semi-major axis displays in km ("altitudes, semi-major axes shall be
    displayed in km"); the four angles (inclination/RAAN/argument of
    periapsis/true anomaly) display in degrees, matching every angle
    INPUT field this app's own Scenario Editor already uses (e.g.
    ``inclination_deg``) even though ``engine.service`` records them in
    Basilisk's native radians.
    """
    specs = [
        ("semi_major_axis", "Semi-Major Axis", "Semi-major axis", "km", 0.001),
        ("eccentricity", "Eccentricity", "Eccentricity", "-", 1.0),
        ("inclination", "Inclination", "Inclination", "deg", _RAD2DEG),
        ("raan", "RAAN", "RAAN", "deg", _RAD2DEG),
        ("arg_periapsis", "Argument of Periapsis", "Argument of periapsis", "deg", _RAD2DEG),
        ("true_anomaly", "True Anomaly", "True anomaly", "deg", _RAD2DEG),
    ]
    wrapping = ("raan", "arg_periapsis", "true_anomaly")  # [0, 360) deg; inclination stays in [0, 180]
    drifting = ("raan", "arg_periapsis")  # plotted unwrapped where they can be (HF-09)
    for field, title_suffix, y_label, unit, factor in specs:
        wrap_period = 360.0 if field in wrapping else None  # [deg]
        unwraps = field in drifting
        if name.endswith(f".orbit_elements.{field}"):
            return SeriesDisplay(f"Osculating {title_suffix}", y_label, unit, factor, wrap_period=wrap_period,
                                 unwraps=unwraps)
        if name.endswith(f".orbit_elements_mean.{field}"):
            return SeriesDisplay(f"Mean (first-order J2) {title_suffix}", y_label, unit, factor,
                                 wrap_period=wrap_period, unwraps=unwraps)
    return None


_CONTROLLER_TITLES = {
    "geo_station_keeping": "GEO Station-Keeping",
    "libration_station_keeping": "Libration Station-Keeping",
    "station_keeping": "Station-Keeping",
    "phasing_keeping": "Phasing-Keeping",
    "constant_thrust": "Constant-Thrust",
    "finite_burn": "Finite Burn",
}


def _controller_display(name: str) -> SeriesDisplay | None:
    """``"{sc}.<controller>.<field>"`` series from
    ``engine.orbit_maintenance``'s three controllers. ``.delta_v`` is
    handled identically across all three (one shared branch below) and
    ALWAYS displays in raw m/s -- "delta-V shall always be displayed in
    m/s" -- a REVERSAL of an earlier blanket km/s conversion, which real
    user feedback showed was wrong for delta-V specifically even though
    it shares the literal "m/s" unit string with velocity (see
    :func:`legacy_display`).
    """
    for key, label in _CONTROLLER_TITLES.items():
        marker = f".{key}."
        if marker not in name:
            continue
        field = name.rsplit(".", 1)[-1]
        if field == "delta_v":
            return SeriesDisplay(f"{label} Cumulative Delta-V", "Cumulative delta-V", "m/s", 1.0,
                                  {"cumulative_delta_v": "Delta-V"})
        if field == "propellant_remaining":
            return SeriesDisplay(f"{label} Propellant Remaining", "Propellant mass", "kg")
        if field == "propellant_used":
            return SeriesDisplay(f"{label} Propellant Used", "Propellant used", "kg")
        if field == "thrust":
            return SeriesDisplay(f"{label} Thrust", "Thrust", "N")
        if field == "gravity_loss":
            return SeriesDisplay(f"{label} Cumulative Gravity Loss", "Gravity loss", "m/s", 1.0,
                                  {"cumulative_gravity_loss": "Gravity loss"})
        if field == "altitude":
            return SeriesDisplay(f"{label} Altitude Tracking", "Altitude", "km", 0.001,
                                  {"raw": "Raw", "smoothed": "Smoothed (filtered)"})
        if field == "burn_on":
            return SeriesDisplay(f"{label} Thruster State", "Burn on (1) / off (0)", "-", 1.0,
                                  {"east_west": "East-west", "north_south": "North-south"})
        if field == "longitude":
            return SeriesDisplay(f"{label} Longitude", "East longitude", "deg", _RAD2DEG,
                                  {"raw": "Raw", "smoothed": "One-day fit"})
        if field == "inclination":
            return SeriesDisplay(f"{label} Inclination", "Inclination", "deg", _RAD2DEG)
        if field == "separation_error":
            # Already recorded in degrees (engine.service: units="deg") --
            # factor 1.0, no conversion needed.
            return SeriesDisplay(f"{label} Separation Error", "Angle error", "deg")
        if field == "state":
            return SeriesDisplay(f"{label} Controller State", "State", "-")
        if field == "relative_semi_major_axis":
            return SeriesDisplay(f"{label} Relative Semi-Major Axis (follower - chief)",
                                  "Relative semi-major axis", "m")
        return None
    return None


_OPNAV_AXES = {"x": "X", "y": "Y", "z": "Z", "norm": "Magnitude"}
# engine.optical_navigation.result_series: field -> (title, y label, unit, factor, column labels)
_OPNAV_SERIES = {
    "position_error": ("Optical Navigation Position Error (estimate - truth)", "Position error", "km", 0.001,
                       _OPNAV_AXES),
    "velocity_error": ("Optical Navigation Velocity Error (estimate - truth)", "Velocity error", "m/s", 1.0,
                       _OPNAV_AXES),
    "position_3sigma": ("Optical Navigation Position 3-Sigma", "3-sigma", "km", 0.001, _OPNAV_AXES),
    "velocity_3sigma": ("Optical Navigation Velocity 3-Sigma", "3-sigma", "m/s", 1.0, _OPNAV_AXES),
    "measurement": ("Optical Navigation Disk on the Detector", "Pixels", "px", 1.0,
                    {"pixel": "Centre x (pixel)", "line": "Centre y (line)", "radius": "Radius"}),
    "measurement_error": ("Optical Navigation Single-Image Position Error", "Position error", "km", 0.001,
                          _OPNAV_AXES),
    "measurement_state": ("Optical Navigation Image (0 used, 1 behind, 2 off image, 3 too small, 4 night side, "
                          "5 inside)", "State", "-", 1.0, {"state": "State"}),
    "range": ("Optical Navigation Range to the Body", "Range", "km", 0.001, {"range": "Range"}),
    "phase_angle": ("Optical Navigation Phase Angle (Sun-body-camera)", "Phase angle", "deg", 1.0,
                    {"phase_angle": "Phase angle"}),
}


# engine.landmark_navigation.result_series: field -> (title, y label, unit, factor, column labels)
_LANDMARK_SERIES = {
    "position_error": ("Landmark Navigation Position Error (estimate - truth)", "Position error", "m", 1.0,
                       _OPNAV_AXES),
    "velocity_error": ("Landmark Navigation Velocity Error (estimate - truth)", "Velocity error", "mm/s", 1e3,
                       _OPNAV_AXES),
    "position_3sigma": ("Landmark Navigation Position 3-Sigma", "3-sigma", "m", 1.0, _OPNAV_AXES),
    "velocity_3sigma": ("Landmark Navigation Velocity 3-Sigma", "3-sigma", "mm/s", 1e3, _OPNAV_AXES),
    "landmarks_seen": ("Landmark Navigation Landmarks Seen per Image", "Landmarks", "-", 1.0,
                       {"count": "Landmarks seen"}),
    "residual_rms": ("Landmark Navigation Pixel Residuals (rms, before the update)", "Residual", "px", 1.0,
                     {"rms": "RMS residual"}),
}


def _landmark_navigation_display(name: str) -> SeriesDisplay | None:
    """``"{sc}.landmark_navigation.<field>"`` series (``engine.landmark_navigation``)."""
    head, _, field = name.rpartition(".")
    if not head.endswith(".landmark_navigation") or field not in _LANDMARK_SERIES:
        return None
    title, y_label, unit, factor, columns = _LANDMARK_SERIES[field]
    return SeriesDisplay(title, y_label, unit, factor, columns)


def _optical_navigation_display(name: str) -> SeriesDisplay | None:
    """``"{sc}.optical_navigation.<field>"`` series (``engine.optical_navigation``)."""
    head, _, field = name.rpartition(".")
    if not head.endswith(".optical_navigation") or field not in _OPNAV_SERIES:
        return None
    title, y_label, unit, factor, columns = _OPNAV_SERIES[field]
    return SeriesDisplay(title, y_label, unit, factor, columns)


def _comms_and_thermal_display(name: str) -> SeriesDisplay | None:
    """Template 19's comms-pointing series and the reaction-wheel motor
    thermal model -- both featured in template descriptions, and both
    used to show as raw code names."""
    if name.endswith(".comms_pointing.active_mode"):
        return SeriesDisplay("Pointing Mode (0 Sun, 1 ground station)", "Mode", "-", 1.0,
                              {"active_mode": "Mode"})
    if name.endswith(".detumble.active"):
        return SeriesDisplay("Detumble Active (1 while the torque rods detumble)", "Active", "-", 1.0,
                             {"active": "Active"})
    if name.endswith(".detumble.body_rate"):
        return SeriesDisplay("Body Rate Seen by the Detumble", "Body rate", "deg/s", 1.0, {"rate": "Body rate"})
    if name.endswith(".detumble.dipole"):
        return SeriesDisplay("Detumble Dipole (size the B-dot law asks for)", "Dipole moment", "A*m^2", 1.0,
                             {"dipole": "Dipole"})
    if name.endswith(".pointing_modes.mode"):
        return SeriesDisplay("Pointing Mode (0 is the spacecraft's own)", "Mode", "-", 1.0, {"mode": "Mode"})
    if name.endswith(".pointing_modes.pointing_error_deg"):
        return SeriesDisplay("Pointing Error of the Mode in Force", "Pointing error", "deg", 1.0,
                             {"pointing_error": "Pointing error"})
    if name.endswith(".target_pointing.pointing_error_deg"):
        return SeriesDisplay("Pointing Error to the Target (true)", "Pointing error", "deg", 1.0,
                             {"pointing_error": "Pointing error"})
    if name.endswith(".comms_pointing.pointing_error_deg"):
        return SeriesDisplay("Pointing Error", "Pointing error", "deg", 1.0,
                              {"pointing_error_deg": "Pointing error"})
    if name.endswith(".motor_temperature") and ".actuator." in name:
        actuator = name[: -len(".motor_temperature")].rsplit(".actuator.", 1)[-1]
        return SeriesDisplay(f"Motor Temperature: {actuator}", "Temperature", "deg C", 1.0,
                              {"temperature": "Temperature"})
    return None


_DATA_HANDLING_DISPLAYS = {
    "stored": SeriesDisplay("Onboard Data Stored", "Stored data", "Gbit", 1e-9, {"total": "Total"}),
    "downlink_rate": SeriesDisplay("Downlink Rate", "Data rate", "Mbit/s", 1e-6, {"downlink_rate": "Downlink rate"}),
    "data_generated": SeriesDisplay("Data Generated (cumulative)", "Data", "Gbit", 1e-9,
                                    {"data_generated": "Generated"}),
    "data_downlinked": SeriesDisplay("Data Downlinked (cumulative)", "Data", "Gbit", 1e-9,
                                     {"data_downlinked": "Downlinked"}),
    "data_lost": SeriesDisplay("Data Lost to a Full Memory (cumulative)", "Data", "Gbit", 1e-9,
                               {"data_lost": "Lost"}),
}


_JOINT = re.compile(r"\.(?:hinged|sliding)\.(?P<segment>[^.]+)\."
                    r"(?P<leaf>angle|rate|motor_torque|extension|speed|motor_force|hold|power|"
                    r"joint_force|joint_torque)$")
_JOINT_PLOTS = {  # the last part of the name -> title, axis label, unit, factor
    "angle": ("Joint Angle", "Angle", "deg", _RAD2DEG), "rate": ("Joint Rate", "Rate", "deg/s", _RAD2DEG),
    "motor_torque": ("Joint Motor Torque", "Torque", "N*m", 1.0),
    "extension": ("Joint Extension", "Extension", "m", 1.0), "speed": ("Joint Speed", "Speed", "m/s", 1.0),
    "motor_force": ("Joint Motor Force", "Force", "N", 1.0),
    "joint_force": ("Force in the Joint", "Force", "N", 1.0),
    "joint_torque": ("Torque in the Joint", "Torque", "N*m", 1.0),
    "hold": ("Joint Held or Latched", "State", "-", 1.0), "power": ("Segment Solar Cells Power", "Power", "W", 1.0)}


def _joint_display(name: str) -> SeriesDisplay | None:
    """The joints of arms and booms (``engine.arms``)."""
    found = _JOINT.search(name)
    if found is None:
        return None
    title, label, unit, factor = _JOINT_PLOTS[found["leaf"]]
    return SeriesDisplay(f"{title}: {found['segment']}", label, unit, factor,
                         {found["leaf"]: label, "command": "Command", "held": "Held for its move",
                          "latched": "Latched", **_XYZ_LABELS})


def _solar_array_display(name: str) -> SeriesDisplay | None:
    """``"{sc}.solar_array.{array}.<field>"`` series (``engine.solar_arrays``)."""
    if ".solar_array." not in name:
        return None
    array, _, field_name = name.rsplit(".solar_array.", 1)[-1].rpartition(".")
    if field_name == "deflection":
        return SeriesDisplay(f"Solar Array Deflection: {array}", "Deflection", "deg", _RAD2DEG,
                              {"deflection": "Deflection"})
    if field_name == "deflection_rate":
        return SeriesDisplay(f"Solar Array Deflection Rate: {array}", "Deflection rate", "deg/s", _RAD2DEG,
                              {"deflection_rate": "Deflection rate"})
    if field_name == "power":
        return SeriesDisplay(f"Solar Array Power: {array}", "Power", "W", 1.0, {"power": "Power"})
    if field_name == "drive_angle":
        return SeriesDisplay(f"Solar Array Drive Angle: {array}", "Drive angle", "deg", _RAD2DEG,
                              {"drive_angle": "Drive angle"})
    if field_name == "drive_elevation":
        return SeriesDisplay(f"Solar Array Drive Elevation: {array}", "Drive elevation", "deg", _RAD2DEG,
                              {"drive_elevation": "Drive elevation"})
    if field_name == "sun_angle":
        return SeriesDisplay(f"Solar Array Sun Angle: {array}", "Sun angle", "deg", _RAD2DEG,
                              {"sun_angle": "Angle to the Sun"})
    return None


def _data_handling_display(name: str) -> SeriesDisplay | None:
    """``"{sc}.data_handling.<field>"`` series (``engine.data_handling``):
    bits shown in Gbit, rates in Mbit/s."""
    prefix, _, field_name = name.rpartition(".")
    if not prefix.endswith(".data_handling"):
        return None
    return _DATA_HANDLING_DISPLAYS.get(field_name)


# A link's series (engine.links, schema 12): leaf -> (title, axis title, display unit, factor).
_LINK_DISPLAYS = {
    "range": ("Range", "Range", "km", 0.001),
    "range_rate": ("Range Rate", "Range rate", "m/s", 1.0),
    "light_time": ("One-Way Light Time", "Light time", "ms", 1000.0),
    "doppler": ("Doppler Shift", "Doppler shift (received - transmitted)", "kHz", 0.001),
    "doppler_rate": ("Doppler Rate", "Doppler rate", "Hz/s", 1.0),
    "in_view": ("In View", "In view", "-", 1.0),
    "margin": ("Link Margin", "Link margin", "dB", 1.0),
    "link_closed": ("Link Closes", "Link closes", "-", 1.0),
    "data_volume": ("Data Sent", "Data sent", "Gbit", 1e-9),
    "pointing_loss": ("Antenna Pointing Loss", "Pointing loss (both ends)", "dB", 1.0),
    "stored": ("Data Stored On The Relay", "Data stored, not sent yet", "Gbit", 1e-9),
}


def parse_link(name: str) -> tuple[str, str] | None:
    """``(link, leaf)`` of a ``"link.<link>.<leaf>"`` series
    (``engine.links``), or None."""
    parts = name.split(".")
    if len(parts) != 3 or parts[0] != "link" or parts[2] not in _LINK_DISPLAYS:
        return None
    return parts[1], parts[2]


def _link_display(name: str) -> SeriesDisplay | None:
    """A link's series (:func:`parse_link`), titled with the link's name."""
    parsed = parse_link(name)
    if parsed is None:
        return None
    link, leaf = parsed
    title, label, unit, factor = _LINK_DISPLAYS[leaf]
    return SeriesDisplay(f"{title}: link {link}", label, unit, factor, {leaf: label}, standalone_title=True)


# A docking's series (engine.docking, schema 41): leaf -> (title, axis title, display unit, factor).
_DOCKING_DISPLAYS = {
    "joined": ("Ports Joined", "Joined (1 = yes)", "-", 1.0),
    "gap": ("Distance Between The Ports", "Distance", "m", 1.0),
    "misalignment": ("Angle To The Joined Attitude", "Angle", "deg", 1.0),
    "force": ("Force In The Joined Ports", "Force", "N", 1.0),
    "torque": ("Torque In The Joined Ports", "Torque", "N*m", 1.0),
    "approach_error": ("Distance From The Path Of The Approach", "Distance", "m", 1.0),
    "approach_force": ("Force Of The Approach", "Force", "N", 1.0),
    "approach_delta_v": ("Velocity Change Of The Approach", "Velocity change", "m/s", 1.0),
    "approach_propellant": ("Propellant Of The Approach", "Propellant", "kg", 1.0),
}


def parse_docking(name: str) -> tuple[str, str] | None:
    """``(docking, leaf)`` of a ``"docking.<docking>.<leaf>"`` series
    (``engine.docking``), or None."""
    parts = name.split(".")
    if len(parts) != 3 or parts[0] != "docking" or parts[2] not in _DOCKING_DISPLAYS:
        return None
    return parts[1], parts[2]


def _docking_display(name: str) -> SeriesDisplay | None:
    """A docking's series (:func:`parse_docking`), titled with its name."""
    parsed = parse_docking(name)
    if parsed is None:
        return None
    docking, leaf = parsed
    title, label, unit, factor = _DOCKING_DISPLAYS[leaf]
    return SeriesDisplay(f"{title}: docking {docking}", label, unit, factor, {leaf: label}, standalone_title=True)


_MONTE_CARLO_OFFSETS = {"radial": "Radial", "along_track": "Along-track", "cross_track": "Cross-track"}


def _monte_carlo_display(name: str) -> SeriesDisplay | None:
    """A Monte Carlo batch's series (``engine.monte_carlo_results.to_result_set``),
    one column per run (``run_N``) except the spread. Shown in km."""
    if ".monte_carlo." not in name:
        return None
    field = name.rsplit(".monte_carlo.", 1)[1]
    if field == "altitude":
        return SeriesDisplay("Monte Carlo: Altitude, Every Run", "Altitude", "km", 0.001)
    if field == "spread":
        return SeriesDisplay("Monte Carlo: Spread from the Batch Mean (1-sigma)", "1-sigma offset", "km", 0.001,
                             dict(_MONTE_CARLO_OFFSETS))
    if field == "altitude_envelope":
        return SeriesDisplay("Monte Carlo: Altitude, Percentiles of the Runs", "Altitude", "km", 0.001)
    component = field.removesuffix("_envelope").removesuffix("_offset")
    if component in _MONTE_CARLO_OFFSETS and field.endswith("_envelope"):
        return SeriesDisplay(f"Monte Carlo: {_MONTE_CARLO_OFFSETS[component]} Offset, Percentiles of the Runs",
                             "Offset", "km", 0.001)
    if component in _MONTE_CARLO_OFFSETS:
        return SeriesDisplay(f"Monte Carlo: {_MONTE_CARLO_OFFSETS[component]} Offset from the Batch Mean",
                             "Offset", "km", 0.001)
    return None


def parse_access_pair(name: str) -> tuple | None:
    """Recovers ``(gs, sc, field)`` from a ``"{gs}.access_to_{sc}.<field>"``
    series name (``engine.service``'s access-analysis loop, plus
    ``engine.link_budget.link_margin_series``) -- the literal
    ``".access_to_"`` separator both producers use -- or ``None`` if
    ``name`` doesn't match that shape. Shared by :func:`_access_pair_display`
    and ``gui.results_widget.ResultsWidget._build_access_timeline_figure``
    (roadmap item M5) so both agree on exactly which series are "an
    access pair series" and how to recover the station/spacecraft names
    from one.
    """
    if ".access_to_" not in name:
        return None
    prefix, _, field = name.rpartition(".")
    gs, sep, sc = prefix.partition(".access_to_")
    if not sep:
        return None
    return gs, sc, field


def _access_pair_display(name: str) -> SeriesDisplay | None:
    """``"{gs}.access_to_{sc}.<field>"`` series -- see
    :func:`parse_access_pair`. Slant range displays in km,
    elevation/azimuth in degrees -- same length/angle display policy as
    everywhere else in this module.
    """
    parsed = parse_access_pair(name)
    if parsed is None:
        return None
    gs, sc, field = parsed
    pair = f"{gs} -> {sc}"
    if field == "has_access":
        return SeriesDisplay(f"Access Window: {pair}", "Has access", "-", 1.0,
                              {"has_access": "Has access"}, standalone_title=True)
    if field == "slant_range":
        return SeriesDisplay(f"Slant Range: {pair}", "Slant range", "km", 0.001, standalone_title=True)
    if field == "elevation":
        return SeriesDisplay(f"Elevation: {pair}", "Elevation angle", "deg", _RAD2DEG, standalone_title=True)
    if field == "azimuth":
        return SeriesDisplay(f"Azimuth: {pair}", "Azimuth angle", "deg", _RAD2DEG, standalone_title=True)
    if field == "link_margin_db":
        return SeriesDisplay(f"Link Margin: {pair}", "Link margin", "dB", 1.0, standalone_title=True)
    if field == "antenna_off_boresight":
        return SeriesDisplay(f"Antenna Angle off Boresight: {pair}", "Angle off boresight", "deg", 1.0,
                              {"antenna_off_boresight": "Off boresight"}, standalone_title=True)
    if field == "link_closed":
        return SeriesDisplay(f"Link Closes: {pair}", "Link closes", "-", 1.0, {"link_closed": "Link closes"},
                              standalone_title=True)
    return None


def _sensor_display(name: str, series: TimeSeries) -> SeriesDisplay | None:
    """``"{sc}.sensor.{sensor_name}[.accel|.gyro]"`` series -- the sensor
    NAME is user-chosen (``schema.scenario``'s sensor config), so unlike
    every other category here the series name alone can't say which
    sensor TYPE produced it; ``series.columns``/``series.units``
    (already distinct per sensor type in ``engine.service``'s own
    recording code) disambiguate instead.
    """
    if ".sensor." not in name:
        return None
    if name.endswith(".accel"):
        sensor_name = name[: -len(".accel")].rsplit(".sensor.", 1)[-1]
        return SeriesDisplay(f"IMU Accelerometer: {sensor_name}", "Acceleration", series.units, 1.0,
                              dict(_XYZ_LABELS))
    if name.endswith(".albedo"):
        sensor_name = name[: -len(".albedo")].rsplit(".sensor.", 1)[-1]
        return SeriesDisplay(f"Albedo at Coarse Sun Sensor: {sensor_name}", "Albedo (reflected / solar flux)", "-",
                              1.0, {"albedo": "Albedo"})
    if name.endswith(".gyro"):
        sensor_name = name[: -len(".gyro")].rsplit(".sensor.", 1)[-1]
        if series.units == "rad/s":  # display units: deg/s, as the body rate (UI audit B10)
            return SeriesDisplay(f"IMU Gyroscope: {sensor_name}", "Angular rate", "deg/s", _RAD2DEG,
                                  dict(_XYZ_LABELS))
        return SeriesDisplay(f"IMU Gyroscope: {sensor_name}", "Angular rate", series.units, 1.0,
                              dict(_XYZ_LABELS))
    sensor_name = name.rsplit(".sensor.", 1)[-1]
    if tuple(series.columns) == QUATERNION_COLUMNS:  # shown as Markley and Crassidis write it (VAL-7)
        return SeriesDisplay(f"Star Tracker Attitude: {sensor_name}", "Quaternion component", "-", 1.0,
                              dict(QUATERNION_LABELS), order=tuple(QUATERNION_LABELS))
    if tuple(series.columns) == ("output",):
        return SeriesDisplay(f"Coarse Sun Sensor: {sensor_name}", "Output", "-")
    if series.units == "T":
        return SeriesDisplay(f"Magnetometer: {sensor_name}", "Magnetic field", "T", 1.0, dict(_XYZ_LABELS))
    if tuple(series.columns) == ("temperature",):
        return SeriesDisplay(f"Thermal Sensor: {sensor_name}", "Temperature", "deg C", 1.0,
                              {"temperature": "Temperature"})
    return None


def categorize(name: str, series: TimeSeries) -> SeriesDisplay | None:
    """Display metadata for every series ``engine.service``/
    ``engine.link_budget`` are known to produce -- ``None`` for anything
    else, which :func:`legacy_display` falls back on: raw series name as
    title, ``series.units`` unconverted except the ORIGINAL narrow m/m-s
    -> km/km-s rule this project shipped with before this per-category
    system replaced it. That fallback means an uncategorized/future
    series still renders reasonably -- exactly as it would have before
    this feature existed -- rather than erroring or looking unfinished.
    """
    for fn in (_believed_display, _ephemeris_display, _vector_display, _frame_view_display, _libration_display,
               _earth_radiation_display, _orbit_element_display, _controller_display, _comms_and_thermal_display,
               _access_pair_display, _monte_carlo_display, _data_handling_display, _solar_array_display, _joint_display,
               _optical_navigation_display, _landmark_navigation_display, _link_display, _docking_display):
        result = fn(name)
        if result is not None:
            return result
    return _sil_residual_display(name, series) or _blinding_display(name) or _sensor_display(name, series)


_BLINDING = ".blinding."
_BLINDING_COLUMNS = {"sun": "Sun", "earth": "Central body", "moon": "Moon", "blinded": "Blinded by any"}


def _blinding_display(name: str) -> SeriesDisplay | None:
    """A sensor's blinding flags (``<sc>.blinding.<item>``, one column per
    body and one for any, ``analyses.blinding``) and the flag that every
    star tracker is blinded (``<sc>.blinding.all_star_trackers``): 1 while
    blinded, 0 otherwise. The ``earth`` column is the central body's."""
    if _BLINDING not in name:
        return None
    item = name.split(_BLINDING, 1)[1]
    if item == "all_star_trackers":
        return SeriesDisplay("Blinding of all star trackers", "Blinded (1 = yes)", "-",
                             columns={"all_blinded": "All blinded"})
    return SeriesDisplay(f"Blinding of {item}", "Blinded (1 = yes)", "-", columns=dict(_BLINDING_COLUMNS))


_SIL_RESIDUAL = ".sil_residual."
_SIL_COMMAND = ".sil_command."  # the program's commands while a SIL run goes (sil.report.Comparator.live_result)
_SIL_DEBUG = ".sil_debug."  # the program's own values, fsw_debug() (sil.debug, slice SW-12)


def _sil_residual_display(name: str, series: TimeSeries) -> SeriesDisplay | None:
    """A SIL run's residuals of one port (``<spacecraft>.sil_residual.<port>``,
    ``sil.report.SilReport.to_result_set``): titled by the field it
    carries, each column by its readable name (``sil.names``, review
    FSW-UX-11). The unit is the fields' own when the table knows it; else
    the axis points to the comparison table, which has each signal's.
    The program's commands of the live panel
    (``<spacecraft>.sil_command.<port>``, slice SW-15) are titled alike,
    and the program's own debug values (``<spacecraft>.sil_debug.<name>``,
    slice SW-12) by their name."""
    if _SIL_DEBUG in name:
        label = name.split(_SIL_DEBUG, 1)[1]
        return SeriesDisplay(title=f"Debug value {label}", y_label=f"{label} (from fsw_debug)", unit=series.units or "-",
                             columns={"value": label})
    marker = next((m for m in (_SIL_RESIDUAL, _SIL_COMMAND) if m in name), None)
    if marker is None:
        return None
    from .sil.names import port_name, port_unit, signal_names

    port = name.split(marker, 1)[1]
    readable = signal_names(f"{port}.{column}" for column in series.columns)
    residual = marker == _SIL_RESIDUAL
    return SeriesDisplay(title=f"{'Residual of' if residual else 'Command:'} {port_name(port, series.columns)}",
                         y_label="Residual (external - reference)" if residual else "Command of the program",
                         unit=series.units or port_unit(port, series.columns) or "see Signals",
                         columns={column: readable[f"{port}.{column}"] for column in series.columns})


# The Results plot catalog's groups (docs/ux-standard.md, "Results"), in
# the order the catalog lists them.
PLOT_GROUPS = ("Orbit", "Attitude", "Power", "Link", "Data", "Thermal", "Propellant", "Sensors", "Monte Carlo",
               "Flight software", "Other")

_PROPELLANT_ENDINGS = (".delta_v", ".propellant_remaining", ".propellant_used", ".gravity_loss", ".fuel_mass_remaining", ".thruster_on_time")
_ATTITUDE_ENDINGS = (".attitude_sigma_BN", ".body_rate_omega_BN_B", ".sun_heading_body", ".sun_heading_body_estimated",
                     ".control_torque", ".rw_speeds", ".mtb_dipole_commanded")


def plot_group(name: str, series: TimeSeries) -> str:
    """Which of :data:`PLOT_GROUPS` the series ``name`` belongs to in the
    Results plot catalog."""
    if ".monte_carlo." in name:
        return "Monte Carlo"
    if _SIL_RESIDUAL in name or _SIL_COMMAND in name or _SIL_DEBUG in name:
        return "Flight software"
    if name.endswith(_PROPELLANT_ENDINGS):
        return "Propellant"
    if parse_access_pair(name) is not None or parse_link(name) is not None:
        return "Link"
    if name.rpartition(".")[0].endswith(".data_handling"):
        return "Data"
    if name.endswith(".motor_temperature"):
        return "Thermal"
    if ".sensor." in name:
        return "Thermal" if tuple(series.columns) == ("temperature",) else "Sensors"
    if ".optical_navigation." in name or ".landmark_navigation." in name or _BLINDING in name:
        return "Sensors"
    if _JOINT.search(name):
        return "Attitude"
    if ".solar_array." in name:
        return "Power" if name.endswith(".power") else "Attitude"
    if name.endswith(_POWER_ENDINGS):
        return "Power"
    if name.endswith(_ATTITUDE_ENDINGS) or ".comms_pointing." in name or ".pointing_modes." in name or ".target_pointing." in name:
        return "Attitude"
    navigation = re.search(r"\.navigation_error\.(\w+)$", name)
    if navigation is not None:
        return "Orbit" if navigation.group(1) in ("position", "velocity") else "Attitude"
    if (name.endswith((".position_N", ".velocity_N", ".position_P", ".eclipse.illumination_factor"))
            or ".small_body." in name or ".libration." in name or ".earth_radiation." in name
            or ".orbit_elements" in name or parse_docking(name) is not None or any(f".{key}." in name for key in _CONTROLLER_TITLES)):
        return "Orbit"
    return "Other"


_LEGACY_UNIT_CONVERSIONS = {"m": ("km", 0.001), "m/s": ("km/s", 0.001)}


def shown(name: str, series: TimeSeries, recorded: bool = False) -> SeriesDisplay:
    """How ``series`` is plotted: in the display units of :func:`categorize`
    (or :func:`legacy_display`), or with ``recorded`` as it is recorded and
    exported (SI, in the unit the series records). A series that records no
    unit keeps its display: its value would otherwise have none."""
    found = categorize(name, series) or legacy_display(name, series)
    if not recorded or found.factor == 1.0 or not series.units:
        return found
    return replace(found, unit=series.units, factor=1.0,
                   wrap_period=found.wrap_period / found.factor if found.wrap_period else None)


def legacy_display(name: str, series: TimeSeries) -> SeriesDisplay:
    display_unit, factor = _LEGACY_UNIT_CONVERSIONS.get(series.units, (series.units, 1.0))
    return SeriesDisplay(title=name, y_label="", unit=display_unit, factor=factor, standalone_title=True)


# -- the catalog's levels -------------------------------------------------------------
#
# The Results plot catalog nests its entries: topic (PLOT_GROUPS) >
# spacecraft (only when the run has several) > a group of related plots
# (osculating elements, mean elements, station keeping, disturbances, ...)
# > the plot, named by what is left once its parents have said the rest.
# A flat list of "smallsat-1: Mean (first-order J2) Semi-Major Axis" lines
# read as noise (the owner, 2026-11-12: "restructure in more dropdown
# levels").

_SUBGROUPS = (  # (part of the series name, subgroup title, prefix the plot title drops)
    (".orbit_elements_mean.", "Mean elements (first-order J2)", "Mean (first-order J2) "),
    (".orbit_elements.", "Osculating elements", "Osculating "),
    (".station_keeping.", "Station keeping", "Station-Keeping "),
    (".disturbance.", "Disturbances", ""),
    (".earth_radiation.", "Earth radiation pressure", "Earth "),
    (".shading.", "Array shading", ""),
    (".sensor.", "Sensors", ""),
    (_BLINDING, "Blinding", "Blinding of "),
)
_RAW_TITLES = {  # a series without a title of its own: the last part of its name
    "aero_torque": "Aerodynamic torque", "srp_torque": "Solar pressure torque",
    "gravity_gradient_torque": "Gravity-gradient torque", "magnetic_torque": "Magnetic torque",
    "total_torque": "Total disturbance torque", "aero_force": "Aerodynamic force",
    "srp_force": "Solar pressure force", "magnetic_field_body": "Magnetic field (body frame)",
    "power": "Array power with shading",
}
_GROUP_OVERRIDES = ((".disturbance.", "Attitude"), (".shading.", "Power"))


def _humanised(part: str) -> str:
    if part in _RAW_TITLES:
        return _RAW_TITLES[part]
    panel, cells, side = part.rpartition("cells ")
    if cells:  # "cells +y", or "outer cells +y" of a wing with several panels
        return f"Cells shaded, {side} {panel}array"
    text = part.replace("_", " ")
    return text[:1].upper() + text[1:]


def catalog_path(name: str, label: str, group: str) -> tuple[str, str | None, str | None, str]:
    """``(topic, spacecraft, subgroup, plot)`` of a catalog entry: the
    spacecraft its series belongs to (None for a run-wide one, such as the
    Sun's position), the group of related plots it sits in (None alone),
    and its title with the spacecraft and the group's prefix left out."""
    if name.startswith("@"):  # a chart of the whole run, not a series (gui.plot_catalog.ACCESS_TIMELINE)
        return group, None, None, label[:1] + label[1:].lower()
    if name.startswith("ephemeris."):
        body = name.split(".")[1]
        what = "rotation matrix" if name.endswith(".dcm_PN") else "position (EME2000)"
        return group, None, "Sun, Moon and planets", f"{body.capitalize()} {what}"
    link = parse_link(name)
    if link is not None:  # a link's plots, grouped by link (engine.links)
        return group, None, f"Link {link[0]}", _LINK_DISPLAYS[link[1]][0][:1] + _LINK_DISPLAYS[link[1]][0][1:].lower()
    docking = parse_docking(name)
    if docking is not None:  # a docking's plots, grouped by docking (engine.docking)
        title = _DOCKING_DISPLAYS[docking[1]][0]
        return group, None, f"Docking {docking[0]}", title[:1] + title[1:].lower()
    spacecraft, _sep, _rest = name.partition(".")
    for part, topic in _GROUP_OVERRIDES:
        if part in name:
            group = topic
    title = label
    if title.startswith(f"{spacecraft}: "):
        title = title[len(spacecraft) + 2:]
    elif title == name:  # no title of its own
        title = _humanised(name.rsplit(".", 1)[-1])
    for part, subgroup, prefix in _SUBGROUPS:
        if part in name:
            if prefix and title.startswith(prefix):
                title = title[len(prefix):]
            return group, spacecraft, subgroup, title
    return group, spacecraft, None, title
