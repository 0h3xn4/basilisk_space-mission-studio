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

"""The fields of each page of Scenario › Operations
(``gui/operations_editor.py``): one :class:`operations_inputs.Spec` per
field of the operations section's records (``schema/operations.py``),
with the ranges its validation checks, and the columns of each table.

A field that the validation allows only for some kinds (a contact's
shortest duration, a maneuver's impulse) shows only for them and is
cleared when the kind changes; the others keep their value while they do
not show.
"""

from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable

from ..schema import operations as schema
from .display_units import M_TO_KM
from .operations_inputs import Spec

_DAY_S = 86400.0  # [s] the longest activity, setup or teardown
_SECONDS = {"low": 0.0, "high": _DAY_S, "decimals": 1, "step": 10.0}
_PRIORITY = {"low": 1, "high": 99}


def _is(key: str, *values) -> Callable:
    return lambda value_of: value_of(key) in values


def _not(key: str, *values) -> Callable:
    return lambda value_of: value_of(key) not in values


ACTIVITY_KIND_LABELS = (("acquisition", "Acquisition (a target)"), ("contact", "Contact (a pass)"),
                        ("maneuver", "Maneuver"), ("calibration", "Calibration"),
                        ("momentum_management", "Momentum management"), ("user", "User activity"))
POINTING_LABELS = (("sun", "Sun"), ("nadir", "Nadir"), ("target", "Target"), ("station", "Station"),
                   ("inertial", "Inertial (a fixed attitude)"))
FRAME_LABELS = (("vnb", "VNB (velocity, normal, binormal)"), ("rtn", "RTN (radial, along-track, normal)"),
                ("inertial", "Inertial"))
WHAT_IF_LABELS = (("lost_pass", "Lost pass"), ("station_outage", "Station outage"),
                  ("instrument_outage", "Instrument outage"), ("extra_request", "Extra request"),
                  ("delayed_maneuver", "Delayed maneuver"))
PERIOD_LABELS = (("horizon", "In the horizon"), ("day", "Each day"), ("orbit", "Each orbit"))

ACTIVITY_TYPE = (
    Spec("name", "Name", "text", "The name that targets, requests and contacts use. A new name follows into them."),
    Spec("kind", "Kind", "choice", "What the activity is. Targets ask for acquisitions, passes give contacts, "
         "requests ask for the others.", choices=ACTIVITY_KIND_LABELS),
    Spec("pointing", "Pointing", "choice", "Where the spacecraft points during the activity. An acquisition points "
         "at its target or nadir, a contact at the station.", choices=POINTING_LABELS),
    Spec("duration_s", "Duration [s]", "number", "How long the activity lasts. A contact lasts its pass.",
         low=0.0, high=_DAY_S, decimals=1, step=10.0, when=_not("kind", "contact"), clear=None),
    Spec("min_duration_s", "Shortest contact [s]", "number", "The shortest part of a pass that is worth a contact.",
         low=0.0, high=_DAY_S, decimals=1, step=10.0, when=_is("kind", "contact"), clear=None),
    Spec("setup_s", "Setup [s]", "number", "Time before the activity: the pointing is held and the devices warm up.",
         **_SECONDS),
    Spec("teardown_s", "Teardown [s]", "number", "Time after the activity.", **_SECONDS),
    Spec("equipment", "Pointed equipment", "names", "The mounted equipment (a camera, an antenna) whose boresight "
         "points. Give it, or a boresight, not both.", names="equipment", blank="(none: the boresight below)"),
    Spec("boresight_b", "Boresight [-] (body frame)", "vector", "The body axis that points at the target or the "
         "station, when no equipment is given.", optional=True, decimals=3, step=0.1),
    Spec("sun_axis_b", "Axis on the Sun [-] (body frame)", "vector", "Sun pointing: the body axis on the Sun. Not "
         "given: the panel normal.", optional=True, decimals=3, step=0.1, when=_is("pointing", "sun")),
    Spec("sigma_rn", "Reference attitude [-] (MRP)", "vector", "Inertial pointing: the attitude to hold, as "
         "modified Rodrigues parameters of norm 1 or less.", low=-1.0, high=1.0, decimals=4, step=0.05,
         when=_is("pointing", "inertial"), clear=None),
    Spec("instruments", "Instruments on", "checks", "The data handling instruments switched on during the activity.",
         names="instruments"),
    Spec("transmitter", "Transmitter on", "bool", "A contact: the transmitter sends the data down.",
         when=_is("kind", "contact"), clear=False),
    Spec("power_w", "Extra load [W]", "number", "Power drawn on top of the instruments and the transmitter.",
         low=0.0, high=1.0e5, decimals=1),
    Spec("delta_v_m_s", "Impulse [m/s]", "vector", "A maneuver: the impulse, in the frame below.", low=-1.0e4,
         high=1.0e4, decimals=4, step=0.1, when=_is("kind", "maneuver"), clear=None),
    Spec("frame", "Impulse frame", "choice", "The frame of the impulse.", choices=FRAME_LABELS,
         when=_is("kind", "maneuver")),
)

TARGET = (
    Spec("name", "Name", "text", "The target's name. A new name follows into the what-if events and the locks."),
    Spec("kind", "Kind", "choice", "A point (latitude, longitude) or a polygon (its outline).",
         choices=(("point", "Point"), ("polygon", "Polygon"))),
    Spec("priority", "Priority", "int", "1 is the highest. The scheduler places higher priorities first.",
         **_PRIORITY),
    Spec("activity", "Activity type", "names", "The acquisition activity type that images it.",
         names="activity:acquisition"),
    Spec("max_off_nadir_deg", "Largest off-nadir angle [deg]", "number", "The largest angle from nadir at which "
         "the target may be imaged.", low=0.0, high=89.0),
    Spec("latitude_deg", "Latitude [deg]", "number", "Geodetic latitude on WGS-84, north positive.", low=-90.0,
         high=90.0, decimals=4, when=_is("kind", "point"), clear=None),
    Spec("longitude_deg", "Longitude [deg] (east)", "number", "Longitude, east positive.", low=-180.0, high=360.0,
         decimals=4, when=_is("kind", "point"), clear=None),
    # In km, as every altitude of the app; the file keeps altitude_m (audit 2026-12 HF-14).
    Spec("altitude_m", "Altitude [km] (above the ellipsoid)", "number", "Height above the WGS-84 ellipsoid. Shown in "
         "km, saved in the scenario in m (altitude_m).", low=-0.5, high=9.0, decimals=3, step=0.01, scale=M_TO_KM),
    Spec("vertices_deg", "Outline", "pairs", "The polygon's corners, at least three, one per line. It must not "
         "cross the antimeridian.", when=_is("kind", "polygon"), clear=None, empty=None,
         hint="One corner per line: latitude, longitude in degrees"),
    Spec("cell_km", "Sampling cell [km]", "number", "The polygon is sampled on a grid of this size.", low=0.01,
         high=1000.0, decimals=2, when=_is("kind", "polygon"), clear=None),
    Spec("min_coverage", "Coverage needed [-]", "number", "The fraction of the polygon one acquisition must cover.",
         optional=True, low=0.0, high=1.0, decimals=3, step=0.05, when=_is("kind", "polygon"), clear=None),
    Spec("acquisitions", "Acquisitions wanted", "int", "How many acquisitions of the target are wanted.", low=1,
         high=1000),
    Spec("min_elevation_deg", "Lowest elevation [deg] (at the target)", "number", "The spacecraft's lowest "
         "elevation seen from the target.", optional=True, low=0.0, high=90.0),
    Spec("sun_elevation_deg", "Sun elevation [deg] (lowest, highest)", "band", "The Sun's elevation at the target "
         "must be in this band (daylight images).", optional=True, low=-90.0, high=90.0),
    Spec("valid_utc", "Valid (UTC)", "window", "Only acquisitions in this window count. Empty: the whole horizon."),
    Spec("spacecraft", "Spacecraft", "checks", "The planned spacecraft that may image it. None ticked: every "
         "planned spacecraft.", names="planned"),
    Spec("enabled", "Enabled", "bool", "Not ticked: only an extra-request what-if event brings the target in."),
)

REQUEST = (
    Spec("name", "Name", "text", "The request's name. A new name follows into the what-if events and the locks."),
    Spec("activity", "Activity type", "names", "A calibration, momentum management, maneuver or user activity type.",
         names="activity:request"),
    Spec("spacecraft", "Spacecraft", "names", "The planned spacecraft that does it.", names="planned"),
    Spec("priority", "Priority", "int", "1 is the highest.", **_PRIORITY),
    Spec("count", "Count", "int", "How many times, in each period.", low=1, high=1000),
    Spec("per", "Period", "choice", "The period the count is for.", choices=PERIOD_LABELS),
    Spec("window_utc", "Window (UTC)", "window", "The activity must be in this window. Empty: the whole horizon."),
    Spec("at_utc", "At (UTC)", "utc", "A fixed time (a maneuver needs one). A request at a fixed time has no "
         "window, a count of 1 and the period of the horizon."),
    Spec("enabled", "Enabled", "bool", "Not ticked: only an extra-request what-if event brings it in."),
)

STATION = (
    Spec("station", "Ground station", "names", "The ground station of the scenario these settings are for.",
         names="stations"),
    Spec("capacity", "Capacity", "int", "How many spacecraft the station serves at the same time.", low=1,
         high=100),
    Spec("setup_s", "Setup [s]", "number", "Time before each contact.", **_SECONDS),
    Spec("handover_s", "Handover [s]", "number", "Time between two contacts.", **_SECONDS),
    Spec("azimuth_mask", "Horizon mask", "pairs", "The lowest usable elevation from each azimuth on, in increasing "
         "azimuth. Empty: the station's own elevation mask.",
         hint="One point per line: azimuth, lowest elevation in degrees"),
    Spec("unavailable_utc", "Unavailable (UTC)", "windows", "Windows in which the station takes no contact."),
)

SPACECRAFT = (
    Spec("spacecraft", "Spacecraft", "names", "The spacecraft of the scenario these settings are for.",
         names="spacecraft"),
    Spec("default_pointing", "Pointing between activities", "choice", "Where the spacecraft points outside its "
         "activities.", choices=(("sun", "Sun"), ("nadir", "Nadir"))),
    Spec("contact_activity", "Contact activity type", "names", "The contact activity type used on its passes.",
         names="activity:contact", blank="(none: no contacts)"),
    Spec("contact_priority", "Contact priority", "int", "Shared stations: the lower number wins a contested pass.",
         **_PRIORITY),
    Spec("min_soc", "Lowest state of charge [-]", "number", "The battery's lowest planned state of charge.",
         optional=True, low=0.0, high=1.0, decimals=3, step=0.05),
    Spec("max_activities_per_orbit", "Activities per orbit, most", "int", "The most activities in one orbit.",
         optional=True, low=1, high=100000),
    Spec("max_activities_per_day", "Activities per day, most", "int", "The most activities in one day.",
         optional=True, low=1, high=100000),
    Spec("max_contact_s_per_day", "Contact time per day, most [s]", "number", "The most contact time in one day.",
         optional=True, low=0.0, high=_DAY_S, decimals=1, step=60.0),
    Spec("exclusions_utc", "No activities (UTC)", "windows", "Windows in which nothing is planned."),
    Spec("star_tracker_exclusion", "Keep a star tracker clear", "bool", "Keep one star tracker clear of the Sun, "
         "the Earth and the Moon."),
    Spec("agility", "Agility", "title"),
    Spec("agility.source", "Slews from", "choice", "The attitude controller's model (it needs a guidance mode) or "
         "rate and acceleration limits.", choices=(("controller", "The attitude controller"),
                                                   ("limits", "Rate and acceleration limits"))),
    Spec("agility.max_rate_deg_s", "Slew rate, most [deg/s]", "number", "The largest slew rate.", low=0.0,
         high=90.0, decimals=3, step=0.1, when=_is("agility.source", "limits"), clear=None),
    Spec("agility.max_acceleration_deg_s2", "Slew acceleration, most", "number", "The largest slew acceleration.",
         low=0.0, high=90.0, decimals=4, step=0.01, when=_is("agility.source", "limits"), clear=None,
         suffix="°/s²"),
    Spec("detector", "Detector", "title"),
    Spec("detector.pixel_pitch_um", "Pixel pitch", "number", "The detector's pixel pitch, for the ground sample "
         "distance. Give it with the focal length.", optional=True, low=0.0, high=1000.0, decimals=2, suffix="µm"),
    Spec("detector.focal_length_mm", "Focal length", "number", "The imager's focal length.", optional=True,
         low=0.0, high=1.0e5, decimals=1, suffix="mm"),
    Spec("detector.field_of_view_deg", "Field of view [deg] (full cone)", "number", "For a polygon's coverage.",
         optional=True, low=0.0, high=120.0),
    Spec("contingency", "Contingency rules", "title"),
    Spec("contingency.safe_mode_soc", "Safe mode below [-] (state of charge)", "number", "Below it the executor "
         "points at the Sun and switches the instruments off. Give it with the level to go back at.",
         optional=True, low=0.0, high=1.0, decimals=3, step=0.05),
    Spec("contingency.recover_soc", "Back to the plan above [-] (state of charge)", "number", "Above it the plan "
         "goes on.", optional=True, low=0.0, high=1.0, decimals=3, step=0.05),
    Spec("contingency.memory_fraction", "Drop images above [-] (memory used)", "number", "Above it acquisitions "
         "of the priority below or lower are dropped.", optional=True, low=0.0, high=1.0, decimals=3, step=0.05),
    Spec("contingency.drop_priority", "Drop this priority and lower", "int", "The highest priority that is dropped "
         "when the memory is full.", optional=True, **_PRIORITY),
)

WHAT_IF = (
    Spec("kind", "Event", "choice", "What happens.", choices=WHAT_IF_LABELS),
    Spec("at_utc", "At (UTC)", "utc", "When it happens: the pass in progress at this time is lost, or the outage "
         "starts.", when=_is("kind", "lost_pass", "station_outage", "instrument_outage"), clear=None),
    Spec("until_utc", "Until (UTC)", "utc", "When the outage ends.",
         when=_is("kind", "station_outage", "instrument_outage"), clear=None),
    Spec("station", "Ground station", "names", "The station.", names="stations", blank="(not set)",
         when=_is("kind", "lost_pass", "station_outage"), clear=""),
    Spec("spacecraft", "Spacecraft", "names", "The planned spacecraft.", names="planned", blank="(not set)",
         when=_is("kind", "lost_pass", "instrument_outage"), clear=""),
    Spec("instrument", "Instrument", "names", "The instrument that is out.", names="instruments", blank="(not set)",
         when=_is("kind", "instrument_outage"), clear=""),
    Spec("name", "Target or request", "names", "The disabled target or request that comes in, or the maneuver "
         "request that is delayed.", names="targets_requests", blank="(not set)",
         when=_is("kind", "extra_request", "delayed_maneuver"), clear=""),
    Spec("delay_s", "Delay [s]", "number", "How long the maneuver is delayed (negative: earlier).", low=-_DAY_S,
         high=_DAY_S, decimals=1, step=60.0, when=_is("kind", "delayed_maneuver"), clear=None),
)

OVERVIEW = (
    Spec("horizon", "Horizon", "title"),
    Spec("horizon.start_utc", "Start (UTC)", "utc", "The start of the planning horizon, at or after the scenario "
         "epoch."),
    Spec("horizon.end_utc", "End (UTC)", "utc", "The end of the horizon: at most 104 days after its start (one run "
         "flies the plan)."),
    Spec("geometry", "Geometry", "title"),
    Spec("geometry.source", "Source", "choice", "Where the planner's trajectory comes from.",
         choices=(("propagation", "Orbit-only propagation"), ("run", "The last run"),
                  ("analytic", "Analytic (mean elements with J2)"))),
    Spec("geometry.step_s", "Step [s]", "number", "The step of the geometry grid. Window edges are interpolated.",
         low=0.1, high=600.0, decimals=1, step=5.0),
)

SCHEDULER = (
    Spec("scheduler.objective", "Objective", "choice", "Priority first places every higher priority before a "
         "lower one; a weighted sum adds the weights of the priorities below.",
         choices=(("lexicographic", "Priority first (lexicographic)"), ("weighted", "Weighted sum"))),
    Spec("scheduler.improvement_iterations", "Improvement steps", "int", "Steps that try to improve the first "
         "schedule. 0: the first schedule.", low=0, high=100000),
    Spec("scheduler.seed", "Seed", "bigint", "The seed of the improvement steps. The same seed gives the same plan.",
         low=0, high=2 ** 32 - 1),
    Spec("weights", "Score weights", "title"),
    Spec("scheduler.weights.off_nadir", "Off-nadir angle [-]", "number", "Weight of a smaller off-nadir angle.",
         low=0.0, high=1.0e6, decimals=2, step=0.1, default=1.0),
    Spec("scheduler.weights.gsd", "Ground sample distance [-]", "number", "Weight of a finer ground sample distance.",
         low=0.0, high=1.0e6, decimals=2, step=0.1, default=0.0),
    Spec("scheduler.weights.early", "Early in the window [-]", "number", "Weight of an earlier acquisition.",
         low=0.0, high=1.0e6, decimals=2, step=0.1, default=0.0),
    Spec("scheduler.weights.slew", "Slew time [-]", "number", "Weight of a shorter slew.", low=0.0, high=1.0e6,
         decimals=2, step=0.1, default=0.0),
    Spec("priority_weights", "Priority weights", "title"),
    Spec("scheduler.priority_weights", "Weight of each priority", "weights", "The weighted sum's score of a placed "
         "request, by its priority.", when=_is("scheduler.objective", "weighted")),
)

VERIFICATION = (
    Spec("verification.soc_points", "State of charge", "number", "Fly and verify flags a flown state of charge this "
         "many percentage points from the plan.", low=0.0, high=100.0, decimals=1, step=0.5, suffix="points"),
    Spec("verification.memory_fraction", "Memory [-] (fraction of the capacity)", "number", "Flags a flown memory "
         "this far from the plan.", low=0.0, high=1.0, decimals=3, step=0.01),
    Spec("verification.off_nadir_deg", "Off-nadir angle [deg]", "number", "Flags a flown off-nadir angle this far "
         "from the plan.", low=0.0, high=90.0, decimals=2, step=0.1),
    Spec("verification.sun_elevation_deg", "Sun elevation [deg]", "number", "Flags a flown Sun elevation at a "
         "target this far from the plan.", low=0.0, high=90.0, decimals=2, step=0.1),
)


def _number(value, digits: int = 6) -> str:
    return "" if value is None else f"{value:.{digits}g}"


def _label(choices: tuple, value) -> str:
    return dict(choices).get(value, str(value))


@dataclass(frozen=True)
class Column:
    """A table column: its heading (unit in brackets), the cell's text of a record, whether it is a number."""

    heading: str
    text: Callable
    numeric: bool = False


@dataclass(frozen=True)
class ListKind:
    """One table page: the section's list ``group`` of ``record`` items,
    named by ``key``; ``noun`` names an item in the buttons and notes."""

    group: str
    record: type
    key: str  # the attribute that names an item ("" for none: a what-if event)
    noun: str
    title: str  # the tree's node
    intro: str
    empty_text: str
    specs: tuple
    columns: tuple


LISTS = (
    ListKind("activity_types", schema.ActivityTypeConfig, "name", "activity type", "Activity types",
             "The kinds of activity the plan holds and how each is flown: its pointing, duration, devices and power.",
             "An activity type says how an image, a contact, a calibration or a maneuver is flown.",
             ACTIVITY_TYPE,
             (Column("Name", lambda r: r.name), Column("Kind", lambda r: _label(ACTIVITY_KIND_LABELS, r.kind)),
              Column("Pointing", lambda r: _label(POINTING_LABELS, r.pointing)),
              Column("Duration [s]", lambda r: _number(r.duration_s if r.kind != "contact" else r.min_duration_s),
                     True),
              Column("Setup [s]", lambda r: _number(r.setup_s), True), Column("Load [W]", lambda r: _number(r.power_w),
                                                                             True))),
    ListKind("targets", schema.TargetConfig, "name", "target", "Targets",
             "The places to image: a point or a polygon, with its priority, limits and the activity type that images "
             "it.", "A target is a place to image. Import... reads targets from a CSV or GeoJSON file.", TARGET,
             (Column("Name", lambda r: r.name), Column("Priority", lambda r: str(r.priority), True),
              Column("Activity", lambda r: r.activity),
              Column("Latitude [deg]", lambda r: _number(r.latitude_deg), True),
              Column("Longitude [deg]", lambda r: _number(r.longitude_deg), True),
              Column("Wanted", lambda r: str(r.acquisitions), True))),
    ListKind("requests", schema.RequestConfig, "name", "request", "Requests",
             "Activities that are not images: calibrations, momentum management, maneuvers and user activities, a "
             "number of times per period.", "A request asks for a calibration, a maneuver or another activity.",
             REQUEST,
             (Column("Name", lambda r: r.name), Column("Activity", lambda r: r.activity),
              Column("Spacecraft", lambda r: r.spacecraft), Column("Priority", lambda r: str(r.priority), True),
              Column("Count", lambda r: str(r.count), True), Column("Period", lambda r: _label(PERIOD_LABELS, r.per)))),
    ListKind("stations", schema.StationPlanningConfig, "station", "station settings", "Station planning",
             "The planning settings of the ground stations: capacity, setup, handover, the horizon mask and the "
             "windows without contacts.", "A ground station without settings here plans with the defaults.",
             STATION,
             (Column("Station", lambda r: r.station), Column("Capacity", lambda r: str(r.capacity), True),
              Column("Setup [s]", lambda r: _number(r.setup_s), True),
              Column("Handover [s]", lambda r: _number(r.handover_s), True),
              Column("Mask points", lambda r: str(len(r.azimuth_mask or [])), True))),
    ListKind("spacecraft", schema.SpacecraftPlanningConfig, "spacecraft", "planned spacecraft", "Spacecraft planning",
             "The spacecraft the plan is for, with the limits of each: battery, activities, contact time, agility "
             "and the contingency rules.", "The plan needs at least one planned spacecraft.", SPACECRAFT,
             (Column("Spacecraft", lambda r: r.spacecraft),
              Column("Between activities", lambda r: _label((("sun", "Sun"), ("nadir", "Nadir")), r.default_pointing)),
              Column("Contacts", lambda r: r.contact_activity or "none"),
              Column("Lowest charge [-]", lambda r: _number(r.min_soc), True))),
    ListKind("what_if", schema.WhatIfConfig, "", "what-if event", "What-if events",
             "Events that Replan applies to a copy of the inputs: a lost pass, an outage, an extra request, a "
             "delayed maneuver.", "A what-if event changes what Replan plans, not the plan itself.", WHAT_IF,
             (Column("Event", lambda r: _label(WHAT_IF_LABELS, r.kind)), Column("At (UTC)", lambda r: r.at_utc or ""),
              Column("Until (UTC)", lambda r: r.until_utc or ""),
              Column("About", lambda r: ", ".join(v for v in (r.station, r.spacecraft, r.instrument, r.name) if v)))),
)
