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

"""Turns a :class:`schema.scenario.Scenario` into a short, STRUCTURED
"recipe" summary (:func:`explain` -> :class:`ScenarioExplanation`) the
GUI renders as stat tiles / colored badges / a per-spacecraft table /
a formation-geometry diagram (:class:`FormationDiagram`, drawn by
``gui.formation_diagram_widget.FormationDiagramWidget``) -- never as
prose. Basilisk-free, independently-testable (same precedent as
:mod:`engine.constellation`'s own docstring describes about itself).

This is the "what is this scenario actually doing, at a glance" layer a
real user asked for directly: the app's bundled templates demonstrate
real fidelity, but a hand-built scenario had no equivalent "here's what
you've configured" summary anywhere in the GUI -- only the hand-written,
narrative ``description`` text the bundled templates carry (which a
from-scratch scenario never has). This module is the ALWAYS-CURRENT,
terse counterpart: it reads the scenario's actual current fields on
every call, never narrative/pedagogical prose.

**Design discipline (do not regress this into prose or a bullet-point
wall -- both were tried and explicitly rejected by a real user before
this structured shape was settled on):** every ``StatTile.value``/
``Badge.label``/``note`` string is ONE short, scannable fragment ("Sun
-synchronous, 97.4 deg" -- not a sentence explaining WHY). Where a term
genuinely needs a definition (Sun-synchronous orbit, spherical-harmonics
gravity, third-body perturbation, phasing), this module does not inline
an explanation -- it points at ``USER_MANUAL.md``'s own glossary
(chapter 17) by name, exactly as a bundled template's own hand-written
``description`` text already does elsewhere in this project.

:func:`explain` must NEVER raise -- it is called on every keystroke in
the GUI, often against a mid-edit/genuinely invalid scenario -- and it
builds each section/row CONDITIONALLY, so a trivial from-scratch scenario
renders a short tile row and maybe one badge, not a wall of empty
sections.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from datetime import timedelta, UTC

from .. import constants
from ..config import registry
from ..durations import duration_text
from ..schema.arms import all_segments
from ..schema.epochs import parse_epoch_utc
from ..schema.scenario import INTEGRATOR_TOLERANCE_PARAMETERS, SUN_TRACKING_DRIVES, preset_records
from . import earth_orientation, landmarks, opnav, small_bodies
from .orbit_design import sun_synchronous_inclination_deg
from .roe import min_radial_normal_separation
from .value_consequences import value_mark_records
from .scenario_checks import (gravity_fidelity_notes, pass_summary, scenario_warnings, sequence_length_text,
                              sequence_span)

_logger = logging.getLogger(__name__)

_BODY_RADIUS_KM = constants.CENTRAL_BODY_EQUATORIAL_RADIUS_KM  # [km] the one set
_EARTH_REQUATOR_KM = _BODY_RADIUS_KM["earth"]  # [km]

# How close a classical-elements orbit's own inclination must be to the
# computed Sun-synchronous value (at its own semi-major axis/eccentricity)
# to call it "Sun-synchronous" -- wide enough to tolerate the 2-decimal
# rounding every bundled template's own inclination_deg already carries
# (see engine.orbit_design.sun_synchronous_inclination_deg's own comment),
# narrow enough that an unrelated inclination (e.g. 51.6 deg) never matches:
# the parameter explain.sso_tolerance_deg. Explain's rules are named
# parameters, explain.<name> (config.parameters, docs/models/explain.md).


def rule(name: str, scenario=None):
    """Explain's rule ``explain.<name>`` in effect for ``scenario``."""
    return registry.value(f"explain.{name}", scenario)


@dataclass
class StatTile:
    label: str
    value: str


@dataclass
class Badge:
    label: str
    kind: str = "neutral"  # "neutral" | "accent" | "success" | "warning"
    spacecraft: str = ""  # set on a 3D model's badge: the GUI opens that spacecraft's model on a click


@dataclass
class SpacecraftFactRow:
    name: str
    facts: dict[str, str] = field(default_factory=dict)  # short column_label -> value


@dataclass
class ExplanationSection:
    title: str
    badges: list[Badge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # short relational one-liners only, rare


@dataclass
class FormationDiagram:
    """Everything a along-track phasing-keeping diagram needs to depict
    the real control mechanism -- a target separation held within a
    hysteresis band, not just the two names involved. Deliberately holds
    only ``PhasingKeepingConfig`` fields that are already fixed at
    scenario-design time (no live telemetry -- that's
    ``mission_dashboard_widget``'s job, which needs an actual run):
    ``target_separation_km`` is the FIRST entry of a schedule (the
    initial/current target); ``tolerance_fraction`` is the outer "trigger
    a correction" band, ``restore_tolerance_fraction`` the inner,
    tighter "stop correcting, settled" band -- together they're the
    actual deadband/hysteresis control law, not just one number.
    """

    chief_name: str
    follower_name: str
    target_separation_km: float
    tolerance_fraction: float
    restore_tolerance_fraction: float


@dataclass
class RoeDiagram:
    """An ROE formation's targets, for the e/i-vector diagram
    (``gui.roe_diagram_widget``): each target's start day and its six
    relative orbital elements [m], in ``engine.roe.ROE_LABELS`` order."""

    chief_name: str
    follower_name: str
    targets: list[tuple[float, list[float]]]  # (start day, a times the ROE [m])


@dataclass
class SimulationSummary:
    """The Simulation section (slice TR-R2-18, decision TR-101): how the
    run integrates and records, its tasks and its modules per spacecraft,
    and what it does not model. Values are rows, never sentences:
    ``settings`` rows of (name, value, unit) for a ``ValueSheet``;
    ``tasks`` and ``modules`` rows of text under :data:`TASK_HEADERS` and
    :data:`MODULE_HEADERS` for a ``ValueTable``, from the record of
    ``pipeline.json`` (``engine.pipeline_export.build``), empty without
    one; ``not_modelled`` and ``notes`` one line each for a ``NoteList``."""

    settings: list[tuple[str, str, str]] = field(default_factory=list)
    tasks: list[list[str]] = field(default_factory=list)
    modules: list[list[str]] = field(default_factory=list)
    not_modelled: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    # The force model (slice TR-R4-03): rows under FORCE_HEADERS, and what no
    # scenario of this app models (NEVER_MODELLED), one line each.
    forces: list[list[str]] = field(default_factory=list)
    never_modelled: list[str] = field(default_factory=list)


@dataclass
class ScenarioExplanation:
    headline: str
    stat_tiles: list[StatTile] = field(default_factory=list)
    sections: list[ExplanationSection] = field(default_factory=list)
    spacecraft_table: list[SpacecraftFactRow] = field(default_factory=list)  # empty if < 2 spacecraft
    formation_diagrams: list[FormationDiagram] = field(default_factory=list)  # one per phasing_keeping spacecraft
    roe_diagrams: list[RoeDiagram] = field(default_factory=list)  # one per roe_formation spacecraft


def _models_oblateness(gravity) -> bool:
    """Sun-synchronous precession comes from Earth's J2, so it only exists
    when the gravity model includes it (degree 2 or more)."""
    return (gravity is not None and getattr(gravity, "central_body", "") == "earth"
            and (getattr(gravity, "central_body_degree", 0) or 0) >= 2)


def _is_sun_synchronous(orbit, gravity, scenario=None) -> bool:
    if not _models_oblateness(gravity):
        return False
    if getattr(orbit, "type", None) != "classical_elements":
        return False
    sma = orbit.semi_major_axis_km
    inc = orbit.inclination_deg
    if not sma or inc is None or sma <= 0:
        return False
    try:
        target = sun_synchronous_inclination_deg(sma, orbit.eccentricity or 0.0)
    except (ValueError, ArithmeticError, ZeroDivisionError):
        return False
    return abs(inc - target) <= rule("sso_tolerance_deg", scenario)


def _orbit_summary(orbit, gravity, scenario=None) -> str:
    orbit_type = getattr(orbit, "type", None)
    if orbit_type == "classical_elements":
        sma = orbit.semi_major_axis_km
        inc = orbit.inclination_deg
        if sma is None or inc is None:
            return "Classical elements"
        label = "SSO" if _is_sun_synchronous(orbit, gravity, scenario) else "Classical"
        if small_bodies.body(getattr(gravity, "central_body", "earth")) is not None:
            return f"{label} {inc:g} deg, {sma:g} km from the centre"  # a small body has no single radius
        # Above the central body, not always Earth (audit L21).
        altitude_km = sma - _BODY_RADIUS_KM.get(getattr(gravity, "central_body", "earth"), _EARTH_REQUATOR_KM)
        return f"{label} {inc:g} deg, {altitude_km:.0f} km alt"
    if orbit_type == "cartesian":
        return "Cartesian state"
    if orbit_type == "tle":
        return "TLE"
    if orbit_type == "libration_point":
        from .libration_series import describe

        return describe(orbit)[:1].upper() + describe(orbit)[1:]
    return "Orbit"


def _orbit_rows(orbit, gravity, scenario=None) -> list[tuple[str, str, str]]:
    """:func:`_orbit_summary` as rows of (label, value, unit): the kind of
    orbit, then its inclination and its altitude (from the centre, for a
    small body), so a tile holds one value, not a sentence of numbers (UI
    audit UI-14). The units are the code's spelling ("deg", "km")."""
    if getattr(orbit, "type", None) != "classical_elements":
        return [("Orbit", _orbit_summary(orbit, gravity, scenario), "")]
    sma, inc = orbit.semi_major_axis_km, orbit.inclination_deg
    if sma is None or inc is None:
        return [("Orbit", "Classical elements", "")]
    rows = [("Orbit", "SSO" if _is_sun_synchronous(orbit, gravity, scenario) else "Classical", ""),
            ("Inclination", f"{inc:g}", "deg")]
    body = getattr(gravity, "central_body", "earth")
    if small_bodies.body(body) is not None:
        return rows + [("From the centre", f"{sma:g}", "km")]
    return rows + [("Altitude", f"{sma - _BODY_RADIUS_KM.get(body, _EARTH_REQUATOR_KM):.0f}", "km")]


def orbit_rows(scenario) -> list[tuple[str, str, str]]:
    """The Overview's orbit tile as rows of (label, value, unit), for a
    scenario of one spacecraft ([] otherwise: the spacecraft table has each
    orbit). :func:`explain`'s "Orbit" tile keeps its text. Never raises."""
    try:
        if len(scenario.spacecraft) != 1:
            return []
        return _orbit_rows(scenario.spacecraft[0].orbit, scenario.gravity, scenario)
    except Exception:  # noqa: BLE001 -- as explain(): a half-edited scenario has no rows
        _logger.debug("Explain tab: the orbit's rows could not be made", exc_info=True)
        return []


# Plain names for the attitude modes (shown instead of their code names;
# the window's forms show them too, gui.field_text.GUIDANCE_MODE_LABELS).
FSW_MODE_NAMES = {
    "inertial3D": "Inertial hold",
    "hillPoint": "Orbit-frame (nadir) pointing",
    "velocityPoint": "Velocity pointing",
    "sunSafePoint": "Sun pointing",
    "locationPointing": "Target pointing",
    "attitudeTimeline": "Attitude timeline",
    "spinStabilised": "Spin-stabilised",
    "momentumBias": "Momentum bias (nadir)",
}


def _mode_name(fsw_mode: str) -> str:
    return FSW_MODE_NAMES.get(fsw_mode, fsw_mode)


def _gravity_summary(gravity) -> str:
    body = gravity.central_body.capitalize()
    if getattr(gravity, "polyhedral_gravity", False):
        body_part = f"{body} shape model"
        if gravity.third_body_perturbers:
            return f"{body_part} + {'/'.join(b.capitalize() for b in gravity.third_body_perturbers)}"
        return body_part
    if gravity.central_body_degree <= 0:
        body_part = f"Point-mass {body}"
    else:
        body_part = f"Degree-{gravity.central_body_degree} {body}"
    if gravity.third_body_perturbers:
        return f"{body_part} + {'/'.join(b.capitalize() for b in gravity.third_body_perturbers)}"
    return body_part


def _spacecraft_control_summary(sc) -> str:
    parts = []
    if sc.fsw_mode:
        parts.append(_mode_name(sc.fsw_mode))
    if sc.flight_software is not None:
        parts += _own_flight_software(sc.flight_software)
    if sc.station_keeping is not None:
        parts.append("station-keeping")
    if sc.geo_station_keeping is not None:
        parts.append("GEO station-keeping")
    if sc.libration_station_keeping is not None:
        parts.append("libration station-keeping")
    if sc.phasing_keeping is not None:
        parts.append("phasing-keeping")
    if sc.roe_formation is not None:
        parts.append(f"ROE formation ({sc.roe_formation.control_law})")
    if sc.constant_thrust is not None:
        parts.append("constant-thrust")
    if sc.momentum_dumping is not None:
        parts.append("RW desat (thrusters)")
    if sc.magnetic_momentum_management is not None:
        parts.append("RW desat (torque rods)")
    if not parts:
        return "none"
    return ", ".join(parts)


def _own_flight_software(section) -> list[str]:
    """The user's own flight software chain and pointing modes in words."""
    parts = [f"modules {' > '.join(m.module for m in section.chain)}"] if section.chain else []
    if section.modes:
        parts.append("switches to " + ", ".join(f"{m.name} ({_mode_name(m.fsw_mode)})" for m in section.modes))
    return parts


def _spacecraft_propellant_kg(sc) -> float:
    total = 0.0
    if sc.station_keeping is not None:
        total += sc.station_keeping.propellant_kg
    if sc.geo_station_keeping is not None:
        total += sc.geo_station_keeping.propellant_kg
    if sc.libration_station_keeping is not None:
        total += sc.libration_station_keeping.propellant_kg
    if sc.constant_thrust is not None:
        total += sc.constant_thrust.propellant_kg
    if sc.fuel_tank is not None:
        total += sc.fuel_tank.propellant_mass_kg
    return total


def _roe_notes(scenario) -> list[str]:
    """Each ROE target in words: where the follower sits and how close the
    two can come in the radial/cross-track plane (passive safety)."""
    notes = []
    for sc in scenario.spacecraft:
        if sc.roe_formation is None:
            continue
        for index, target in enumerate(sc.roe_formation.targets):
            da, dl, dex, dey, dix, diy = target.roe_m
            margin = min_radial_normal_separation(target.roe_m, 1.0)  # [m] the ROE are in metres
            safety = (f"closest radial/cross-track approach {margin:.0f} m"
                      if margin > rule("passive_safety_margin_m", scenario)
                      else "the orbits cross in the radial/cross-track plane: not passively safe")
            notes.append(f"{sc.name} from day {target.start_day:g}: {abs(dl):.0f} m "
                         f"{'ahead of' if dl >= 0 else 'behind'} {sc.roe_formation.chief_spacecraft}, "
                         f"{math.hypot(dex, dey):.0f} m radial and {math.hypot(dix, diy):.0f} m cross-track "
                         f"motion; {safety}" + ("" if abs(da) < 1e-9 else f"; relative semi-major axis {da:g} m"))
        chief = next((c for c in scenario.spacecraft if c.name == sc.roe_formation.chief_spacecraft), None)
        note = _differential_drag_note(sc, chief, scenario) if chief is not None else None
        if note:
            notes.append(note)
    return notes


def _ballistic_coefficient(sc) -> float:
    """Drag coefficient x area / dry mass [m^2/kg] of flat-plate drag (0 without drag)."""
    return sc.drag_coeff * sc.drag_area_m2 / sc.dry_mass_kg if sc.enable_drag else 0.0


def _differential_drag_note(follower, chief, scenario=None) -> str | None:
    """Whether the follower's flat-plate drag differs from the chief's by
    more than ``explain.differential_drag_fraction`` (5 %), and what the
    ROE guidance does about it; ``None`` when it does not, or when either
    uses facets (attitude-dependent area)."""
    if follower.facets or chief.facets or not (follower.enable_drag or chief.enable_drag):
        return None
    mine, theirs = _ballistic_coefficient(follower), _ballistic_coefficient(chief)
    if abs(mine - theirs) <= rule("differential_drag_fraction", scenario) * max(mine, theirs):
        return None
    config = follower.roe_formation
    if config.control_law != "impulsive":
        handling = "the continuous law's feedback corrects it"
    elif config.differential_drag:
        handling = "the guidance measures the decay it causes and compensates it"
    else:
        handling = "corrected as an error ('Compensate differential drag' is off)"
    return (f"{follower.name}: drag coefficient x area / dry mass {mine:.4f} m^2/kg against "
            f"{chief.name}'s {theirs:.4f}: differential drag; {handling}")


def _formation_section(scenario) -> ExplanationSection | None:
    badges: list[Badge] = []
    if any(sc.station_keeping is not None for sc in scenario.spacecraft):
        badges.append(Badge("Station-keeping", "accent"))
    if any(sc.geo_station_keeping is not None for sc in scenario.spacecraft):
        badges.append(Badge("GEO station-keeping (E-W, N-S)", "accent"))
    if any(sc.libration_station_keeping is not None for sc in scenario.spacecraft):
        badges.append(Badge("Libration station-keeping", "accent"))
    if any(sc.phasing_keeping is not None for sc in scenario.spacecraft):
        badges.append(Badge("Phasing-keeping", "accent"))
    laws = {sc.phasing_keeping.control_law for sc in scenario.spacecraft if sc.phasing_keeping is not None}
    for law, label in (("mean_oe", "Basilisk mean-element feedback"), ("hill_pd", "Basilisk Hill-frame PD")):
        if law in laws:
            badges.append(Badge(label, "accent"))
    roe_laws = {sc.roe_formation.control_law for sc in scenario.spacecraft if sc.roe_formation is not None}
    for law, label in (("impulsive", "ROE formation (impulsive)"),
                       ("continuous", "ROE formation (Basilisk mean-element feedback)")):
        if law in roe_laws:
            badges.append(Badge(label, "accent"))
    if any(sc.constant_thrust is not None for sc in scenario.spacecraft):
        badges.append(Badge("Constant thrust", "accent"))
    if not badges:
        return None
    notes = _roe_notes(scenario)
    no_station_keeping = [sc.name for sc in scenario.spacecraft
                           if sc.phasing_keeping is not None and sc.station_keeping is None]
    if no_station_keeping:
        notes.append(f"{', '.join(no_station_keeping)}: phasing keeping needs station-keeping on the same "
                     "spacecraft (User Manual, chapter 17)")
    return ExplanationSection(title="Formation / orbit maintenance", badges=badges, notes=notes)


def _attitude_section(scenario) -> ExplanationSection | None:
    modes = sorted({sc.fsw_mode for sc in scenario.spacecraft if sc.fsw_mode})
    comms_pointing_count = sum(1 for sc in scenario.spacecraft if sc.comms_pointing is not None)
    if not modes and not comms_pointing_count:
        return None
    badges = [Badge(_mode_name(mode), "accent") for mode in modes]
    if comms_pointing_count:
        badges.append(Badge("Comms pointing", "accent"))
    if any(sc.navigation_error is not None and sc.navigation_error.any_error for sc in scenario.spacecraft):
        badges.append(Badge("Navigation error", "accent"))
    return ExplanationSection(title="Attitude control", badges=badges)


def _environment_section(scenario) -> ExplanationSection | None:
    badges: list[Badge] = []
    if any(_is_sun_synchronous(sc.orbit, scenario.gravity, scenario) for sc in scenario.spacecraft):
        badges.append(Badge("Sun-synchronous", "accent"))
    if any(sc.enable_drag for sc in scenario.spacecraft):
        badges.append(Badge("Drag", "accent"))
    if any(sc.enable_srp for sc in scenario.spacecraft):
        badges.append(Badge("Solar radiation pressure", "accent"))
    if any(sc.earth_radiation_pressure for sc in scenario.spacecraft):
        badges.append(Badge(EARTH_RADIATION, "accent"))
    if any(sc.enable_gravity_gradient for sc in scenario.spacecraft):
        badges.append(Badge("Gravity gradient", "accent"))
    if any(sc.facets and (sc.enable_drag or sc.enable_srp) for sc in scenario.spacecraft):
        badges.append(Badge("Facet model (drag/SRP torques)", "accent"))
    for sc in scenario.spacecraft:
        if sc.model is not None:
            badges.append(Badge(f"{sc.name}: 3D model, {len(sc.model.parts)} parts", "neutral", spacecraft=sc.name))
    notes = gravity_fidelity_notes(scenario)
    for sc in scenario.spacecraft:
        offset = math.sqrt(sum(float(v) ** 2 for v in sc.center_of_mass_b_m))
        if offset > 0.0:
            without = " (not used in an orbit-only run)" if scenario.simulation_mode == "orbit_only" else ""
            notes.append(f"{sc.name}: center of mass {100.0 * offset:.1f} cm from B{without}")
    if getattr(scenario.gravity, "central_body", "") == "earth":
        notes += _earth_frame_notes(scenario)
    if not badges:
        return None
    return ExplanationSection(title="Environment", badges=badges, notes=notes)


def _earth_frame_notes(scenario) -> list[str]:
    """The Earth-fixed frame a run will use and its accuracy
    (engine.earth_orientation, ECSS-E-ST-10-09C 5.4.9f)."""
    try:
        start = parse_epoch_utc(scenario.epoch_utc)
        if start.tzinfo is not None:
            start = start.astimezone(UTC).replace(tzinfo=None)
        kernels = earth_orientation.installed()
        notes = earth_orientation.notes(start, start + timedelta(days=scenario.sim_settings.duration_days), kernels)
    except Exception:  # noqa: BLE001 -- a half-edited scenario must never break the Explain tab
        return []
    return notes or [f"Earth orientation: {earth_orientation.EARTH_FIXED_FRAME} from IERS data"]


def _power_comms_section(scenario) -> ExplanationSection | None:
    badges: list[Badge] = []
    if any(sc.power is not None for sc in scenario.spacecraft):
        badges.append(Badge("Power budget", "accent"))
    if any(sc.rf_link is not None for sc in scenario.spacecraft):
        badges.append(Badge("RF link budget", "accent"))
    if not badges:
        return None
    return ExplanationSection(title="Power & comms", badges=badges)


def _solar_array_section(scenario) -> ExplanationSection | None:
    """Flexible arrays (engine.solar_arrays): their mass and first mode, and
    a warning when the recorded samples are too sparse to show the flexing
    (it then aliases into a slower false oscillation)."""
    with_arrays = [sc for sc in scenario.spacecraft if sc.solar_arrays]
    if not with_arrays:
        return None
    badges = [Badge("Flexible solar arrays", "accent")]
    notes = []
    settings = scenario.sim_settings
    sample_s = settings.record_interval_s if settings.record_interval_s > 0 else settings.dynamics_task_rate_s  # [s]
    for sc in with_arrays:
        mass_kg = sum(a.mass_kg for a in sc.solar_arrays)  # [kg]
        lowest_hz = min(a.first_mode_hz for a in sc.solar_arrays)  # [Hz]
        count = len(sc.solar_arrays)
        notes.append(f"{sc.name}: {count} array{'s' if count > 1 else ''}, {mass_kg:g} kg, first mode from "
                     f"{lowest_hz:.3g} Hz")
        fastest_hz = max(a.first_mode_hz for a in sc.solar_arrays)  # [Hz] hub fixed; free, it is higher
        tracking = [a for a in sc.solar_arrays if a.drive in SUN_TRACKING_DRIVES]  # engine.array_drive
        if fastest_hz > 0.5 / sample_s and len(tracking) == len(sc.solar_arrays):  # there for the Sun (SM-12)
            notes.append(f"{sc.name}: recorded every {sample_s:g} s, too slow to show how its arrays flex")
        elif fastest_hz > 0.5 / sample_s:
            badges.append(Badge(f"{sc.name}: samples every {sample_s:g} s alias the flexing", "warning"))
        if tracking:
            slowest = min(a.drive_max_rate_deg_s for a in tracking)  # [deg/s]
            notes.append(f"{sc.name}: {len(tracking)} array{'s' if len(tracking) > 1 else ''} tracking the Sun, "
                         f"drives up to {slowest:g} deg/s" + _drive_options(tracking))
    if any(a.drive in SUN_TRACKING_DRIVES for sc in with_arrays for a in sc.solar_arrays):
        badges.insert(1, Badge("Sun-tracking arrays", "accent"))
    return ExplanationSection(title="Flexible solar arrays", badges=badges, notes=notes)


def _arms_section(scenario) -> ExplanationSection | None:
    """Arms and booms (engine.arms): their segments, mass and moves."""
    notes = []
    for sc in scenario.spacecraft:
        segments = all_segments(sc)
        if segments:
            moves = sum(len(segment.moves) for segment in segments)
            area_m2 = sum(segment.cell_area_m2 for segment in segments)  # [m^2]
            latches = sum(1 for segment in segments if segment.latches)
            more = [f"{latches} that latch{'es' if latches == 1 else ''}"] if latches else []
            more += [f"{area_m2:g} m^2 of solar cells"] if area_m2 > 0.0 else []
            notes.append(f"{sc.name}: {len(sc.hinged_segments)} hinged and {len(sc.sliding_segments)} sliding "
                         f"segment{'s' if len(segments) > 1 else ''}, {sum(s.mass_kg for s in segments):g} kg, "
                         f"{moves} move{'' if moves == 1 else 's'} in the plan" + "".join(f", {part}" for part in more))
    return ExplanationSection(title="Arms and booms", badges=[Badge("Moving segments", "accent")],
                              notes=notes) if notes else None


def _docking_section(scenario) -> ExplanationSection | None:
    """Joined spacecraft (engine.docking): who, from when and until when."""
    notes = []
    for docking in getattr(scenario, "dockings", None) or []:
        start = ("joined from the start" if docking.starts_docked else
                 f"join when the ports are within {docking.capture_distance_m:g} m and {docking.capture_angle_deg:g} deg")
        end = ""
        if docking.release_at_s is not None:
            end = f", separate at {docking.release_at_s:g} s"
            if docking.separation_speed_m_s > 0.0:
                end += f" with {docking.separation_speed_m_s:g} m/s"
        if docking.approach is not None:
            start = (f"{docking.spacecraft_2} flies to {docking.approach.standoff_m:g} m in front of the port from "
                     f"{docking.approach.start_s:g} s on, then in at {docking.approach.closing_speed_m_s:g} m/s, {start}")
        if docking.port_1_segment:
            start = f"port 1 on the segment {docking.port_1_segment}, {start}"
        notes.append(f"{docking.name}: {docking.spacecraft_1} and {docking.spacecraft_2}, {start}{end}")
    return ExplanationSection(title="Docking and separation", badges=[Badge("Joined spacecraft", "accent")],
                              notes=notes) if notes else None


def _drive_options(tracking: list) -> str:
    """The end stops, second axes and drive power of the Sun-tracking
    arrays ``tracking`` (SAD-8 to SAD-10), as text after a comma; "" with
    none of them."""
    parts = []
    two_axis = sum(1 for a in tracking if a.drive == "sun_tracking_two_axis")
    if two_axis:
        parts.append(f"{two_axis} with two axes")
    stopped = sum(1 for a in tracking if a.has_end_stops)
    if stopped:
        parts.append(f"{stopped} with end stops")
    power_w = sum(a.drive_power_w for a in tracking)  # [W]
    if power_w > 0.0:
        parts.append(f"drives draw {power_w:g} W")
    return "".join(f", {part}" for part in parts)


def _data_handling_section(scenario) -> ExplanationSection | None:
    """What the instruments produce, how long the memory lasts and what a
    pass can carry (engine.data_handling) -- arithmetic on the settings,
    before any run."""
    with_data = [sc for sc in scenario.spacecraft if sc.data_handling is not None]
    if not with_data:
        return None
    badges = [Badge("Data handling", "accent")]
    patterns = {sc.rf_link.antenna_pattern for sc in with_data if sc.rf_link is not None}
    if "cosine" in patterns:
        badges.append(Badge("Patch antenna", "neutral"))
    if "table" in patterns:
        badges.append(Badge("Antenna gain table", "neutral"))
    notes = []
    for sc in with_data:
        dh = sc.data_handling
        rate_bps = sum(i.data_rate_bps for i in dh.instruments)  # [bit/s]
        per_day_gbit = rate_bps * 86400.0 / 1e9  # [Gbit/day]
        free_gbit = dh.storage_capacity_gbit - sum(i.initial_data_gbit for i in dh.instruments)  # [Gbit]
        hours = free_gbit * 1e9 / rate_bps / 3600.0 if rate_bps > 0 else float("inf")  # [h]
        notes.append(f"{sc.name}: {per_day_gbit:.3g} Gbit/day; memory full in {hours:.3g} h")
        pass_minutes = registry.value("data_handling.explainer_pass_minutes", scenario)  # [min] "per pass" only
        if sc.rf_link is None:
            badges.append(Badge(f"{sc.name}: no downlink (no RF link)", "warning"))
        elif not scenario.ground_stations:
            badges.append(Badge(f"{sc.name}: no ground station to downlink to", "warning"))
        else:
            per_pass_gbit = sc.rf_link.data_rate_bps * pass_minutes * 60.0 / 1e9  # [Gbit]
            notes.append(f"{sc.name}: {sc.rf_link.data_rate_bps / 1e6:.3g} Mbit/s, "
                         f"{per_pass_gbit:.3g} Gbit per {pass_minutes:g}-min pass")
    return ExplanationSection(title="Data handling", badges=badges, notes=notes)


def _optical_navigation_section(scenario) -> ExplanationSection | None:
    """How large the central body's disk is on the camera, at periapsis
    and apoapsis of an orbit given by its elements, and whether the camera
    is pointed (engine.opnav) -- arithmetic on the settings, before any run."""
    with_camera = [sc for sc in scenario.spacecraft if sc.optical_navigation is not None]
    if not with_camera:
        return None
    badges = [Badge("Optical navigation (Basilisk pixelLineConverter + relativeODuKF)", "accent")]
    notes = []
    radius_m = opnav.BODY_RADIUS_M.get(scenario.gravity.central_body)
    for sc in with_camera:
        camera = sc.optical_navigation
        width, height = camera.resolution_px
        notes.append(f"{sc.name}: {camera.field_of_view_deg:g} deg camera, {width} x {height} px, one image every "
                     f"{camera.measurement_interval_s:g} s; images beyond {camera.max_phase_angle_deg:g} deg phase "
                     "are not used")
        if radius_m is not None and sc.orbit.type == "classical_elements":
            x_scale, _ = opnav.pixel_scales(math.radians(camera.field_of_view_deg), camera.resolution_px)
            a_m = sc.orbit.semi_major_axis_km * 1000.0  # [m]
            sizes = []
            for label, r_m in (("periapsis", a_m * (1.0 - sc.orbit.eccentricity)),
                               ("apoapsis", a_m * (1.0 + sc.orbit.eccentricity))):
                if r_m > radius_m:
                    sizes.append((label, math.tan(math.asin(radius_m / r_m)) / x_scale))  # [px]
            if sizes:
                notes.append(f"{sc.name}: the disk is " + " and ".join(
                    f"{2.0 * size:.0f} px across at {label}" for label, size in sizes))
            if any(2.0 * size > min(width, height) for _, size in sizes):
                badges.append(Badge(f"{sc.name}: the disk is larger than the image near periapsis", "warning"))
            if any(size < camera.min_radius_px for _, size in sizes):
                badges.append(Badge(f"{sc.name}: the disk is smaller than the usable size near apoapsis", "warning"))
        if scenario.simulation_mode == "orbit_only":
            notes.append(f"{sc.name}: orbit only, so the camera points at the body perfectly")
        elif sc.fsw_mode != "locationPointing" or sc.fsw_params.get("target_body") != scenario.gravity.central_body:
            badges.append(Badge(f"{sc.name}: the camera is not pointed at the central body (use locationPointing "
                                "on it)", "warning"))
        else:
            boresight_b = opnav.mrp_to_dcm(camera.camera_mrp_cb).T @ (0.0, 0.0, 1.0)
            axis = sc.fsw_params.get("pHat_B") or (0.0, 0.0, 1.0)
            norm = math.sqrt(sum(c * c for c in axis))
            cosine = sum(b * c for b, c in zip(boresight_b, axis)) / norm if norm > 0.0 else -1.0
            if cosine < math.cos(math.radians(rule("camera_axis_tolerance_deg", scenario))):
                badges.append(Badge(f"{sc.name}: locationPointing's pointing axis (pHat_B) is not the camera's "
                                    "boresight", "warning"))
    return ExplanationSection(title="Optical navigation", badges=badges, notes=notes)


def _small_body_section(scenario) -> ExplanationSection | None:
    """The small body's data files, its spin against the orbit, and each
    landmark camera's pixel size on the surface -- before any run."""
    body = small_bodies.body(scenario.gravity.central_body)
    if body is None:
        return None
    gravity = "shape model (Basilisk polyhedralGravityModel)" if scenario.gravity.polyhedral_gravity else "point mass"
    badges = [Badge(f"{body.title}: {gravity}", "accent")]
    if not scenario.gravity.polyhedral_gravity:
        badges.append(Badge("Point-mass gravity: close to an elongated body this is tens of percent off", "warning"))
    rotation_h = 2.0 * math.pi / body.spin_rad_s / 3600.0  # [h]
    notes = [f"{body.title} turns once every {rotation_h:.2f} h (pck00010); the shadow is a sphere of "
             f"{body.mean_radius_m / 1000.0:g} km"]
    for sc in scenario.spacecraft:
        if sc.orbit.type == "classical_elements" and sc.orbit.semi_major_axis_km:
            a_m = sc.orbit.semi_major_axis_km * 1000.0  # [m]
            period_h = 2.0 * math.pi * math.sqrt(a_m ** 3 / body.gm_m3_s2) / 3600.0  # [h]
            notes.append(f"{sc.name}: one orbit takes {period_h:.1f} h, {period_h / rotation_h:.1f} turns of "
                         f"{body.title}")
        camera = sc.landmark_navigation
        if camera is None:
            continue
        width, height = camera.resolution_px
        notes.append(f"{sc.name}: {camera.landmark_count} landmarks; {camera.field_of_view_deg:g} deg camera, "
                     f"{width} x {height} px, one image every {camera.measurement_interval_s:g} s")
        if sc.orbit.type == "classical_elements" and sc.orbit.semi_major_axis_km:
            pixel_rad = landmarks.pixel_pitch_m(math.radians(camera.field_of_view_deg), width) \
                / landmarks.FOCAL_LENGTH_M  # [rad]
            low_m = sc.orbit.semi_major_axis_km * 1000.0 * (1.0 - sc.orbit.eccentricity) - body.mean_radius_m  # [m]
            if low_m > 0.0:
                notes.append(f"{sc.name}: about {low_m * pixel_rad:.1f} m on the surface per pixel at the lowest "
                             "point (above the mean radius)")
        if scenario.simulation_mode == "orbit_only":
            notes.append(f"{sc.name}: orbit only, so the camera points at the body's centre")
        elif sc.fsw_mode != "locationPointing" or sc.fsw_params.get("target_body") != body.name:
            badges.append(Badge(f"{sc.name}: the landmark camera is not pointed at {body.title} (use "
                                "locationPointing on it)", "warning"))
    return ExplanationSection(title="Small body", badges=badges, notes=notes)


def _ground_stations_section(scenario) -> ExplanationSection | None:
    if not scenario.ground_stations:
        return None
    try:
        passes = pass_summary(scenario)  # predicted from the initial orbits -- see engine.scenario_checks
    except Exception:  # noqa: BLE001 -- explain() must never raise
        passes = []
    return ExplanationSection(
        title="Ground stations",
        badges=[Badge(gs.name, "neutral") for gs in scenario.ground_stations],
        notes=passes,
    )


def _checks_section(scenario) -> ExplanationSection | None:
    """Setups that can't do what they're configured for -- shown first, so
    they are seen before a long run (see engine.scenario_checks)."""
    warnings = scenario_warnings(scenario)
    if not warnings:
        return None
    return ExplanationSection(
        title="Check before running",
        badges=[Badge(f"{len(warnings)} to check", "warning")],
        notes=warnings,
    )


def value_mark_lines(records: list[dict]) -> list[str]:
    """One line per value used in place of the one computed (edited or
    overridden), from ``value_mark_records``: the path, the values, the
    reason and what it changes. Values still as computed get none."""
    lines = []
    for record in records:
        if record["status"] == "computed":
            continue
        line = f"{record['path']}: {record['status']}, {record['value_used']:g} in place of {record['value']:g}"
        if record.get("reason"):
            line += f" ({record['reason']})"
        line += "".join(f". {change}" for change in record.get("consequences", []))
        lines.append(line)
    return lines


def preset_lines(records: list[dict]) -> list[str]:
    """One line per spacecraft made from a preset, from ``preset_records``:
    how many of its values are as the preset gave them, and those changed."""
    lines = []
    for record in records:
        line = f"{record['spacecraft']}: from preset {record['preset']}, {record['kept']} of {record['values']} " \
               "values as it gave them"
        changed = record["changed"]
        if changed:
            line += "; changed: " + ", ".join(
                f"{c['path']} {c['preset']:g} -> " + ("removed" if c["now"] is None else f"{c['now']:g}")
                for c in changed[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
        lines.append(line)
    return lines


def _value_marks_section(scenario) -> ExplanationSection | None:
    """The values SpaceMissionStudio computed, those used in their place,
    and the spacecraft made from a preset (the transparency plan, Phase 5b;
    schema.scenario.ValueMark, PresetRecord)."""
    if not scenario.value_marks and not scenario.presets:
        return None
    records = value_mark_records(scenario)
    counts = {status: sum(r["status"] == status for r in records) for status in ("computed", "edited", "overridden")}
    kinds = {"computed": "neutral", "edited": "warning", "overridden": "accent"}
    badges = [Badge(f"{count} {status}", kinds[status]) for status, count in counts.items() if count]
    if scenario.presets:
        badges.append(Badge(f"{len(scenario.presets)} from a preset", "neutral"))
    return ExplanationSection(
        title="Computed and overridden values",
        badges=badges,
        notes=value_mark_lines(records) + preset_lines(preset_records(scenario)),
    )


def override_lines(overrides) -> list[str]:
    """One line per override of the scenario (schema 32, decision OV-8):
    what it replaces, with what, and why."""
    lines = []
    for override in overrides:
        if override.kind == "value":
            given = override.value if not isinstance(override.value, list) else (
                "[" + ", ".join(f"{item:g}" for item in override.value) + "]")
            what = f"set to {given:g}" if not isinstance(given, str) else f"set to {given}"
        elif override.kind == "message":
            what = f"from the file {override.file}"
        else:
            what = f"replaced by the plugin's {override.plugin}"
        lines.append(f"{override.target}: {what} ({override.reason})")
    return lines


def _overrides_section(scenario) -> ExplanationSection | None:
    """The values, messages and modules the scenario replaces on purpose
    (transparency R6-02, decision OV-8): the build applies them last."""
    overrides = getattr(scenario, "overrides", None) or []
    if not overrides:
        return None
    badges = [Badge(f"{count} {kind}" + ("s" if count > 1 else ""), "accent")
              for kind in ("value", "message", "module")
              if (count := sum(override.kind == kind for override in overrides))]
    return ExplanationSection(title="Overrides", badges=badges, notes=override_lines(overrides))


def _formation_diagrams(scenario) -> list[FormationDiagram]:
    diagrams = []
    for sc in scenario.spacecraft:
        pk = sc.phasing_keeping
        # The diagram shows the drift-orbit law's trigger/restore band; the
        # Basilisk laws (engine.formation_control) have no band.
        if pk is None or not pk.target_separation_km or pk.control_law != "drift_orbit":
            continue
        diagrams.append(FormationDiagram(
            chief_name=pk.chief_spacecraft,
            follower_name=sc.name,
            target_separation_km=pk.target_separation_km[0],
            tolerance_fraction=pk.tolerance_fraction,
            restore_tolerance_fraction=pk.restore_tolerance_fraction,
        ))
    return diagrams


def _roe_diagrams(scenario) -> list[RoeDiagram]:
    return [RoeDiagram(chief_name=sc.roe_formation.chief_spacecraft, follower_name=sc.name,
                       targets=[(t.start_day, list(t.roe_m)) for t in sc.roe_formation.targets])
            for sc in scenario.spacecraft if sc.roe_formation is not None and sc.roe_formation.targets]


def _monte_carlo_section(scenario) -> ExplanationSection | None:
    mc = scenario.monte_carlo
    if not mc.enabled:
        return None
    return ExplanationSection(
        title="Monte Carlo",
        badges=[Badge(f"{mc.num_runs} runs", "accent")],
    )


def _duration_label(days: float) -> str:
    """"2 h 15 min" rather than "0.09375 d" for short runs
    (durations.duration_text)."""
    return duration_text(days * 86400.0)


def _run_length(scenario) -> str:
    """The Duration, or with a Mission Sequence how long its steps run
    (audit G4: Overview said 2.4 h for template 23, whose run lasts 1.26 h)."""
    span = sequence_span(scenario)
    if span is None:
        return _duration_label(scenario.sim_settings.duration_days)
    return f"{sequence_length_text(span)} (sequence)"


# -- the Simulation section (slice TR-R2-18, decision TR-101) ---------------------------------------------

TASK_HEADERS = ["Task", "Process", "Rate [Hz]", "Period [s]", "Priority", "Modules"]
TASK_NUMERIC = (2, 3, 4, 5)  # the columns of TASK_HEADERS that hold numbers
MODULE_HEADERS = ["Spacecraft", "Modules", "Flight software"]
MODULE_NUMERIC = (1, 2)
SHARED_OWNER = "shared"  # the owner of a module of no spacecraft, as engine.pipeline_export.summary_line names it
_INTEGRATOR_NAMES = {"euler": "Euler", "rk2": "RK2", "rkf45": "RKF45", "rkf78": "RKF78",
                     "dp87": "Prince-Dormand 8(7)"}


def _simulation_settings(scenario) -> list[tuple[str, str, str]]:
    """The integrator, its step and tolerances, the recording interval and
    the random seed, as (name, value, unit) rows."""
    settings = scenario.sim_settings
    integrator = scenario.run_integrator()
    name = _INTEGRATOR_NAMES.get(integrator, integrator)
    if integrator != settings.integrator:
        name += (f" (instead of {_INTEGRATOR_NAMES.get(settings.integrator, settings.integrator)}: "
                 "the thrusters fire in pulses shorter than a step)")
    rows = [("Integrator", name, ""),
            ("Integration step", f"{settings.dynamics_task_rate_s:g}", "s")]
    tolerances = INTEGRATOR_TOLERANCE_PARAMETERS.get(integrator)  # the adaptive ones only
    if tolerances is not None:
        rows += [("Relative tolerance", f"{registry.value(f'dynamics.{tolerances[0]}', scenario):g}", "-"),
                 ("Absolute tolerance", f"{registry.value(f'dynamics.{tolerances[1]}', scenario):g}", "-")]
    if settings.record_interval_s > 0:
        rows.append(("Recording interval", f"{settings.record_interval_s:g}", "s"))
    else:
        rows.append(("Recording interval", "every step", ""))
    # The task rates (decision TRATE-1): shown only when they make a task of their own.
    for title, rate in (("Environment every", settings.environment_task_rate_s),
                        ("Flight software every", settings.fsw_task_rate_s)):
        if settings.separate_task(rate):
            rows.append((title, f"{rate:g}", "s"))
    if settings.ephemeris != "DE430":  # the planetary ephemeris (decision EPH-1): shown when not the default
        rows.append(("Ephemeris", settings.ephemeris, ""))
    rows.append(("Random seed", str(settings.seed), ""))
    return rows


def _third_bodies(names: str, ephemeris: str) -> str:
    """The third-body force as set: "Sun, Moon: point masses", with the
    ephemeris named when it is not the default (decision EPH-1)."""
    if not names:
        return "Off"
    return f"{names}: point masses" + ("" if ephemeris == "DE430" else f", {ephemeris}")


def _pipeline_matches(scenario, pipeline: dict) -> bool:
    """The record was built from this scenario: the same name and the same
    spacecraft, in the same order."""
    return (pipeline.get("scenario") == scenario.name
            and list(pipeline.get("spacecraft", ())) == [sc.name for sc in scenario.spacecraft])


def _task_rows(pipeline: dict) -> list[list[str]]:
    return [[task["name"], task["process"], f"{task['rate_hz']:g}", f"{task['period_s']:g}", str(task["priority"]),
             str(task["modules"])] for task in pipeline.get("tasks", ())]


def _module_rows(pipeline: dict) -> list[list[str]]:
    """The count of modules and of flight software modules of each
    spacecraft, in the record's order, then the shared ones."""
    counts: dict[str, list[int]] = {name: [0, 0] for name in pipeline.get("spacecraft", ())}
    for module in pipeline.get("modules", ()):
        owner = module.get("spacecraft") or SHARED_OWNER
        count = counts.setdefault(owner, [0, 0])
        count[0] += 1
        count[1] += bool(module.get("flight_software"))
    if SHARED_OWNER in counts:
        counts[SHARED_OWNER] = counts.pop(SHARED_OWNER)  # last
    return [[owner, str(total), str(fsw)] for owner, (total, fsw) in counts.items() if total]


def _spacecraft_list(names: list[str], every: int) -> str:
    """"" when every spacecraft is named, otherwise ": a, b"."""
    return "" if len(names) == every else ": " + ", ".join(names)


def _not_modelled(scenario) -> list[str]:
    """What the scenario leaves out of the dynamics, one line per model:
    the gravity terms, the forces and torques switched off (on every
    spacecraft, or the spacecraft named)."""
    gravity, spacecraft = scenario.gravity, scenario.spacecraft
    body = small_bodies.body(gravity.central_body)
    title = body.title if body is not None else gravity.central_body.capitalize()
    lines = []
    if body is not None:
        if not gravity.polyhedral_gravity:
            lines.append(f"The shape of {title}: its gravity is a point mass")
    elif not gravity.central_body_degree:
        lines.append(f"The gravity harmonics of {title}: its gravity is a point mass")
    if not gravity.third_body_perturbers:
        lines.append("Third-body gravity (Sun, Moon, planets)")
    count = len(spacecraft)
    switched = [("Atmospheric drag", [sc.name for sc in spacecraft if not sc.enable_drag]),
                ("Solar radiation pressure", [sc.name for sc in spacecraft if not sc.enable_srp])]
    if gravity.central_body == "earth":  # the app has this force around the Earth only (decision ERP-6)
        switched.append((EARTH_RADIATION, [sc.name for sc in spacecraft if not sc.earth_radiation_pressure]))
    for label, off in switched:
        if off:
            lines.append(label + _spacecraft_list(off, count))
    if gravity.central_body not in ("earth", "sun"):
        lines.append("Albedo and infrared pressure of the central body")
    if scenario.simulation_mode != "full_attitude":
        lines.append("Attitude dynamics: orbit only")
        return lines
    no_gradient = [sc.name for sc in spacecraft if not sc.enable_gravity_gradient]
    if no_gradient:
        lines.append("Gravity-gradient torque" + _spacecraft_list(no_gradient, count))
    no_facets = [sc.name for sc in spacecraft if not sc.facets and (sc.enable_drag or sc.enable_srp)]
    if no_facets:
        lines.append("Drag and solar radiation pressure torques (no facets)"
                     + _spacecraft_list(no_facets, len([sc for sc in spacecraft if sc.enable_drag or sc.enable_srp])))
    return lines


EARTH_RADIATION = "Earth albedo and infrared pressure"  # the force of spacecraft[].earth_radiation_pressure
FORCE_HEADERS = ["Spacecraft", "Force", "Model"]
EVERY_SPACECRAFT = "All"  # the Spacecraft column of a force every spacecraft shares
# What no run of this app models, whatever the scenario (slice TR-R4-03). The albedo and infrared
# pressure of the Earth is a choice of each spacecraft (schema 34), so _not_modelled lists it when off.
NEVER_MODELLED = (
    "General relativity (the Schwarzschild, Lense-Thirring and de Sitter terms)",
    "Solid Earth, ocean and pole tides: the gravity field is static",
    "Thermal re-radiation, outgassing and other small spacecraft forces",
    "Thermospheric winds: in drag the air only turns with the planet",
)


@dataclass(frozen=True)
class ForceTerm:
    """One force of the dynamics (slice TR-R4-03): who it acts on
    (:data:`EVERY_SPACECRAFT` for a scenario-wide one), its name, the model
    as set, and the scenario field that sets it ("gravity.central_body_degree",
    "spacecraft[sat-1].enable_drag") for a link to that field."""

    spacecraft: str
    force: str
    model: str
    path: str

    def row(self) -> list[str]:
        return [self.spacecraft, self.force, self.model]


_ATMOSPHERE_NAMES = {"nrlmsise00": "NRLMSISE-00", "exponential": "exponential atmosphere",
                     "tabular": "tabular atmosphere", "constant": "constant atmosphere"}


def _atmosphere_name(space_weather) -> str:
    """The atmosphere model drag uses, as set: the table of the tabular
    one, the density of the constant one (decisions AT-1, AT-2)."""
    model = space_weather.atmosphere_model
    name = _ATMOSPHERE_NAMES.get(model, model)
    if model == "constant" and space_weather.constant_density_kg_m3 is not None:
        return f"{name} {space_weather.constant_density_kg_m3:g} kg/m³"
    if model == "tabular" and space_weather.atmosphere_table == "user":
        file = str(space_weather.atmosphere_table_file or "").replace("\\", "/").rsplit("/", 1)[-1]
        return f"{name}, your table {file}" if file else name
    return name


def _gravity_model(gravity) -> str:
    """The central body's gravity model, as set."""
    from ..schema.scenario import GRAVITY_FIELDS, ZONAL_ABOVE_DEGREE

    if small_bodies.body(gravity.central_body) is not None:
        return "Polyhedron of the shape model" if gravity.polyhedral_gravity else "Point mass"
    if gravity.central_body_degree and gravity.central_body in GRAVITY_FIELDS:
        name = GRAVITY_FIELDS[gravity.central_body][0]
        order = getattr(gravity, "central_body_order", None)
        if order is not None and order < gravity.central_body_degree:  # decision GO-1
            return f"{name}, degree {gravity.central_body_degree}, order {order}"
        full = ZONAL_ABOVE_DEGREE.get(gravity.central_body, gravity.central_body_degree)
        if full < gravity.central_body_degree:
            return f"{name}, degree {gravity.central_body_degree}, zonal terms only" + (
                f" above degree {full}" if full > 1 else "")
        return f"{name}, degree and order {gravity.central_body_degree}"
    return "Point mass"


def force_model(scenario) -> list[ForceTerm]:
    """Each force term of ``scenario``'s dynamics, in the order a reader
    meets them: the central body's gravity and the third bodies for every
    spacecraft, then per spacecraft drag, solar radiation pressure, around the
    Earth its albedo and infrared pressure and, with attitude, the
    gravity-gradient torque. A force switched off is listed
    as "Off" (it is also in the Not modelled list)."""
    gravity = scenario.gravity
    body = small_bodies.body(gravity.central_body)
    title = body.title if body is not None else gravity.central_body.capitalize()
    third = ", ".join(name.capitalize() for name in gravity.third_body_perturbers)
    terms = [ForceTerm(EVERY_SPACECRAFT, f"Gravity of {title}", _gravity_model(gravity),
                       "gravity.polyhedral_gravity" if body is not None else "gravity.central_body_degree"),
             ForceTerm(EVERY_SPACECRAFT, "Third-body gravity", _third_bodies(third, scenario.sim_settings.ephemeris),
                       "gravity.third_body_perturbers")]
    atmosphere = _atmosphere_name(scenario.space_weather)
    attitude = scenario.simulation_mode == "full_attitude"
    shadow = ("shadow of the central body" if registry.value("dynamics.shadowing_bodies", scenario) == "central_body"
              else "shadows of the tracked bodies")
    for sc in scenario.spacecraft:
        faceted = attitude and bool(sc.facets)
        shape = f"{len(sc.facets)} facets" if faceted else "cannonball"
        drag = (f"{atmosphere}, {shape}" + ("" if faceted else f", Cd {sc.drag_coeff:g}, {sc.drag_area_m2:g} m²")
                if sc.enable_drag else "Off")
        srp = (f"{shape}, {shadow}"
               + ("" if faceted else f", Cr {sc.srp_coeff:g}, {sc.srp_area_m2:g} m²") if sc.enable_srp else "Off")
        terms += [ForceTerm(sc.name, "Atmospheric drag", drag, f"spacecraft[{sc.name}].enable_drag"),
                  ForceTerm(sc.name, "Solar radiation pressure", srp, f"spacecraft[{sc.name}].enable_srp")]
        if gravity.central_body == "earth":
            radiation = (f"{shape}, on the area and coefficient of the solar pressure" if not faceted
                         else f"{shape}, with the solar pressure's optical properties")
            terms.append(ForceTerm(sc.name, EARTH_RADIATION, radiation if sc.earth_radiation_pressure else "Off",
                                   f"spacecraft[{sc.name}].earth_radiation_pressure"))
        if attitude:
            terms.append(ForceTerm(sc.name, "Gravity-gradient torque", "On" if sc.enable_gravity_gradient else "Off",
                                   f"spacecraft[{sc.name}].enable_gravity_gradient"))
    return terms


def not_modelled_lines(scenario) -> list[str]:
    """What ``scenario``'s run leaves out: the forces it switches off, then
    what no run models (:data:`NEVER_MODELLED`), one line each."""
    return _not_modelled(scenario) + list(NEVER_MODELLED)


def simulation_summary(scenario, pipeline: dict | None = None) -> SimulationSummary | None:
    """The Simulation section of ``scenario`` (:class:`SimulationSummary`).
    ``pipeline``: the record of ``pipeline.json`` of a build of this
    scenario (a run's ``ResultSet.pipeline``), the source of the tasks and
    the modules, so that they agree with ``spacemissionstudio pipeline``;
    a record of another scenario or none gives a note in their place.
    Without Basilisk. Never raises: None for a scenario it cannot read.
    A function of its own, as :func:`orbit_rows` and :func:`tile_traces`,
    so that :func:`explain` and the golden files keep their shape
    (decision TR-101)."""
    try:
        return _simulation_summary(scenario, pipeline)
    except Exception:  # noqa: BLE001 -- as explain(): a half-edited scenario must never break the tab
        _logger.debug("Explain tab: the Simulation section could not be made", exc_info=True)
        return None


def _simulation_summary(scenario, pipeline: dict | None) -> SimulationSummary:
    summary = SimulationSummary(settings=_simulation_settings(scenario), not_modelled=_not_modelled(scenario),
                                forces=[term.row() for term in force_model(scenario)],
                                never_modelled=list(NEVER_MODELLED))
    if pipeline and pipeline.get("modules") and _pipeline_matches(scenario, pipeline):
        summary.tasks = _task_rows(pipeline)
        summary.modules = _module_rows(pipeline)
        summary.notes.append("Tasks and modules as the last run built them (pipeline.json); an edit since then "
                             "shows after the next run")
    elif pipeline and pipeline.get("modules"):
        summary.notes.append("The last run built another scenario: run this one to see its tasks and modules")
    else:
        summary.notes.append("Tasks and modules: after a run, or from the command spacemissionstudio pipeline")
    return summary


def explain(scenario) -> ScenarioExplanation:
    """Never raises -- called on every keystroke in the GUI, often
    against a mid-edit/invalid scenario. The Simulation section is
    :func:`simulation_summary`.
    """
    try:
        return _explain(scenario)
    except Exception:  # noqa: BLE001 -- see docstring: must never raise
        _logger.debug("Explain tab: the scenario could not be explained", exc_info=True)
        return ScenarioExplanation(headline=getattr(scenario, "name", "") or "(unnamed scenario)")


def _explain(scenario) -> ScenarioExplanation:
    spacecraft = scenario.spacecraft

    stat_tiles = [
        StatTile("Spacecraft", str(len(spacecraft))),
        StatTile("Duration", _run_length(scenario)),
        StatTile("Gravity", _gravity_summary(scenario.gravity)),
    ]
    if len(spacecraft) == 1:
        stat_tiles.append(StatTile("Orbit", _orbit_summary(spacecraft[0].orbit, scenario.gravity, scenario)))
    if scenario.simulation_mode != "full_attitude":
        stat_tiles.append(StatTile("Mode", "Orbit only"))

    # One section that fails (a half-edited scenario) is left out and
    # logged; it used to blank the whole tab, with nothing logged (L21).
    sections = []
    for build in (_checks_section, _value_marks_section, _overrides_section, _formation_section, _attitude_section,
                  _environment_section, _power_comms_section, _data_handling_section, _solar_array_section, _arms_section,
                  _docking_section,
                  _optical_navigation_section, _small_body_section, _ground_stations_section,
                  _monte_carlo_section):
        try:
            section = build(scenario)
        except Exception:  # noqa: BLE001 -- see explain(): the tab must never break
            _logger.debug("Explain tab: %s failed; the section is left out", build.__name__, exc_info=True)
            continue
        if section is not None:
            sections.append(section)

    spacecraft_table: list[SpacecraftFactRow] = []
    if len(spacecraft) >= 2:
        # Spacecraft with identical facts share one row (a 6-satellite
        # constellation used to repeat the same row six times).
        groups: dict = {}
        for sc in spacecraft:
            propellant_kg = _spacecraft_propellant_kg(sc)
            facts = {
                "Orbit": _orbit_summary(sc.orbit, scenario.gravity, scenario),
                "Control": _spacecraft_control_summary(sc),
                "Propellant": f"{propellant_kg:g} kg" if propellant_kg > 0 else "-",
            }
            groups.setdefault(tuple(facts.items()), (facts, []))[1].append(sc.name)
        for facts, names in groups.values():
            if len(names) > 2:
                label = f"{names[0]} ... {names[-1]} ({len(names)})"
            else:
                label = ", ".join(names)
            spacecraft_table.append(SpacecraftFactRow(name=label, facts=facts))

    return ScenarioExplanation(
        headline=scenario.name or "(unnamed scenario)",
        stat_tiles=stat_tiles,
        sections=sections,
        spacecraft_table=spacecraft_table,
        formation_diagrams=_formation_diagrams(scenario),
        roe_diagrams=_roe_diagrams(scenario),
    )


# -- traces of the tiles (slice TR-R1b-13, decision TR-72) ------------------------------------------------


def _setting_trace(label: str, value, unit: str, inputs, equation: str = "the value as set"):
    """A tile that shows what the scenario sets (kind "input")."""
    from .trace import Trace

    return Trace(label, label.lower().replace(" ", "_"), value, unit, equation, "the scenario", tuple(inputs),
                 equation_id="explain.setting", id=f"explain/{label.lower().replace(' ', '_')}", kind="input")


def _run_length_trace(scenario):
    """The Duration tile: the Duration, or what the Mission Sequence's
    steps fix (``scenario_checks.sequence_span``), in days."""
    from .trace import Quantity, Trace

    span = sequence_span(scenario)
    if span is None:
        days = float(scenario.sim_settings.duration_days)
        return Trace("Duration", "T", days, "[d]", "T = the Duration", "the scenario",
                     (Quantity("Duration", "T_set", days, "[d]", "scenario: sim_settings.duration_days"),),
                     notes=(f"Shown as {_duration_label(days)}.",), equation_id="explain.run_length",
                     id="explain/duration")
    start = parse_epoch_utc(scenario.epoch_utc)
    inputs, notes = [], []
    for index, command in enumerate(scenario.mission_sequence):
        if not command.enabled or command.kind != "propagate":
            continue
        stop = command.params.get("stop_condition", "duration")
        if stop == "duration":
            inputs.append(Quantity(f"step {index + 1}: propagate for", f"dT_{index + 1}",
                                   float(command.params["duration_days"]), "[d]",
                                   f"scenario: mission_sequence[{index}] (its duration_days)"))
        elif stop == "epoch":
            target_d = (parse_epoch_utc(command.params["stop_epoch_utc"]) - start).total_seconds() / 86400.0
            inputs.append(Quantity(f"step {index + 1}: propagate until, from the epoch", f"t_{index + 1}",
                                   target_d, "[d]", f"scenario: mission_sequence[{index}] (its stop_epoch_utc)"))
    if span.open_steps:
        notes.append(f"{span.open_steps} step(s) stop at an event or a condition: their length is known only "
                     "when they run, so they are not in T.")
    if span.burns:
        notes.append(f"{span.burns} finite burn(s): their burn times depend on the mass when they start, so they are "
                     "not in T.")
    notes.append(f"Shown as {sequence_length_text(span)} (sequence).")
    return Trace("Duration", "T", span.fixed_s / 86400.0, "[d]",
                 "T = sum of the steps' durations; a step until an epoch ends at max(T, t)", _OWN_RULE,
                 tuple(inputs), notes=tuple(notes), equation_id="explain.run_length", id="explain/duration")


_OWN_RULE = "SpaceMissionStudio's own"


def _orbit_traces(scenario) -> dict:
    """The orbit's tiles of a scenario of one spacecraft: its kind (and the
    Sun-synchronous test), its inclination, and its altitude (or its
    distance from the centre of a small body)."""
    from .trace import Quantity, Trace

    sc = scenario.spacecraft[0]
    orbit, gravity = sc.orbit, scenario.gravity
    if getattr(orbit, "type", None) != "classical_elements" or orbit.semi_major_axis_km is None \
            or orbit.inclination_deg is None:
        return {"Orbit": _setting_trace("Orbit", _orbit_summary(orbit, gravity, scenario), "[-]",
                                        [Quantity("orbit type", "type", getattr(orbit, "type", ""), "[-]",
                                                  "scenario: orbit.type")])}
    sma, inc, ecc = float(orbit.semi_major_axis_km), float(orbit.inclination_deg), float(orbit.eccentricity or 0.0)
    a = Quantity("semi-major axis", "a", sma, "[km]", "scenario: orbit.semi_major_axis_km")
    i = Quantity("inclination", "i", inc, "[deg]", "scenario: orbit.inclination_deg")
    body = getattr(gravity, "central_body", "earth")
    traces = {"Inclination": _setting_trace("Inclination", inc, "[deg]", [i])}
    if small_bodies.body(body) is not None:
        traces["From the centre"] = _setting_trace("From the centre", sma, "[km]", [a])
    else:
        radius = _BODY_RADIUS_KM.get(body, _EARTH_REQUATOR_KM)
        traces["Altitude"] = Trace(
            "Altitude", "h", sma - radius, "[km]", "h = a - R", _OWN_RULE,
            (a, Quantity(f"equatorial radius of {body}", "R", radius, "[km]",
                         "constant: CENTRAL_BODY_EQUATORIAL_RADIUS_KM")),
            notes=("The altitude of a circle of radius a above the equator: not the altitude of the "
                   "perigee or the apogee.",), equation_id="explain.altitude", id="explain/altitude")
    j2 = _models_oblateness(gravity)
    tolerance = float(rule("sso_tolerance_deg", scenario))
    inputs = (i, a, Quantity("eccentricity", "e", ecc, "[-]", "scenario: orbit.eccentricity"),
              Quantity("gravity degree of the central body", "n", int(getattr(gravity, "central_body_degree", 0)
                                                                      or 0), "[-]",
                       "scenario: gravity.central_body_degree"),
              Quantity("tolerance", "tol", tolerance, "[deg]", "parameter: explain.sso_tolerance_deg"))
    notes = []
    intermediates = ()
    try:
        target = sun_synchronous_inclination_deg(sma, ecc) if sma > 0 else None
    except (ValueError, ArithmeticError, ZeroDivisionError):
        target = None
    if target is not None:
        intermediates = (Quantity("Sun-synchronous inclination at a and e", "i_SSO", target, "[deg]",
                                  "computed: orbit_design.sun_synchronous_inclination_deg (J2, rounded to 0.01)"),)
    if target is None:
        notes.append("No inclination is Sun-synchronous at this semi-major axis and eccentricity.")
    if not j2:
        notes.append("The gravity model has no J2 of the Earth (degree below 2, or another body): no orbit is "
                     "Sun-synchronous in it.")
    verdict = "SSO" if _is_sun_synchronous(orbit, gravity, scenario) else "Classical"
    traces["Orbit"] = Trace("Orbit", "orbit", verdict, "[-]",
                            "SSO when the gravity has the Earth's J2 and |i - i_SSO(a, e)| <= tol", _OWN_RULE,
                            inputs, intermediates, tuple(notes), equation_id="explain.sso_test", id="explain/orbit")
    return traces


def tile_traces(scenario) -> dict:
    """The trace of each tile of Explain, by the tile's label: Spacecraft,
    Duration, Gravity, Mode and, for one spacecraft, Orbit, Inclination
    and Altitude (or From the centre). Never raises: a half-edited
    scenario gives the traces it can ({} at worst)."""
    from .trace import Quantity, Trace

    traces: dict = {}
    try:
        names = [sc.name for sc in scenario.spacecraft]
        traces["Spacecraft"] = Trace(
            "Spacecraft", "N", len(names), "[-]", "N = the number of spacecraft", _OWN_RULE,
            tuple(Quantity(f"spacecraft {k + 1}", f"sc_{k + 1}", name, "[-]", f"scenario: spacecraft[{name}]")
                  for k, name in enumerate(names)), equation_id="explain.count", id="explain/spacecraft")
        traces["Duration"] = _run_length_trace(scenario)
        gravity = scenario.gravity
        traces["Gravity"] = _setting_trace("Gravity", _gravity_summary(gravity), "[-]", [
            Quantity("central body", "body", gravity.central_body, "[-]", "scenario: gravity.central_body"),
            Quantity("degree of the central body", "n", int(gravity.central_body_degree or 0), "[-]",
                     "scenario: gravity.central_body_degree"),
            Quantity("shape model", "poly", bool(getattr(gravity, "polyhedral_gravity", False)), "[-]",
                     "scenario: gravity.polyhedral_gravity"),
            Quantity("third bodies", "third", ", ".join(gravity.third_body_perturbers) or "none", "[-]",
                     "scenario: gravity.third_body_perturbers")],
            "the gravity model as set: point mass at degree 0")
        if scenario.simulation_mode != "full_attitude":
            traces["Mode"] = _setting_trace("Mode", "Orbit only", "[-]", [
                Quantity("simulation mode", "mode", scenario.simulation_mode, "[-]", "scenario: simulation_mode")])
        if len(scenario.spacecraft) == 1:
            traces.update(_orbit_traces(scenario))
    except Exception:  # noqa: BLE001 -- as explain(): a half-edited scenario gives the traces it can
        _logger.debug("Explain tab: a tile's trace could not be made", exc_info=True)
    return traces
