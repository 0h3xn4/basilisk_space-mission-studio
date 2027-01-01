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

"""A "Customize" dialog for each bundled template
mission (``spacemissionstudio/scenarios/templates/``) -- built in response to
a direct request that a user be able to "recreate the desired scenario
themselves or even tweak some parameters a little bit" from a template,
without first learning the full ``ScenarioEditorWidget`` form (every
field on every spacecraft/sensor/actuator/mission-sequence command).

Deliberately a CURATED subset, not a generic reflection of every
dataclass field: each :class:`TemplateWizardSpec` below exposes only the
handful of parameters that template's own ``description`` already calls
out under "Try changing:" (see ``scripts/_generate_templates.py``), each
with its own plain-language label/help text -- a focused, approachable
flow, not a second copy of the full editor. ``gui/load_scenario_widget.py``
shows one standalone "Customize: <template name>..." button for every
template with a registered spec here; every other template still only
opens straight into the full editor via the existing "Open Template"
button, unchanged.

Every bundled template ('01' through '29') has a registered spec. The
first pass covered three representative ones ('03' GEO station-keeping,
'18' LEO station-keeping, '07' full attitude + hardware + power) to
validate the spec format and the UX before this full rollout -- adding a
template's spec is just another :class:`TemplateWizardSpec` entry in
:data:`_SPECS` below; the wizard machinery itself
(:class:`TemplateCustomizeWizard`) is already generic over any spec.
Not every field is a literal copy of its template's own "Try changing:"
text: a few (e.g. '06'/'11'/'15's initial attitude tip, in place of a
fsw_mode STRING swap; '04's constellation altitude/inclination applied
uniformly across every generated satellite, in place of a
total_satellites/num_planes REGENERATION) were chosen as the closest
SAFE, scalar-field equivalent instead -- each such substitution is
explained in that spec's own ``intro``/comment. Two things no spec here
ever exposes, even when a template's own "Try changing:" mentions them:
``fsw_mode`` (switching it needs a structurally different fsw_params
set, not a spin-box edit) and ``dynamics_task_rate_s`` (several
templates' own comments document a real, confirmed NaN-divergence risk
from setting this too coarse -- see HISTORY.md).

The wizard operates on an in-memory COPY of the template's ``Scenario``
(via ``Scenario.from_dict(scenario.to_dict())``, the same round-trip
``tests/test_scenario_templates.py`` already trusts) -- the original
template file on disk is never touched, matching how "Open Template"
itself already behaves (templates are read-only starting points, saved
elsewhere via File > Save As). ``result_scenario()`` returns that copy
with every page's values applied; the caller (``MainWindow``) is
responsible for validating it and opening it in the full editor (see
``gui/main_window.py``'s ``_on_load_scenario_customized``) -- the exact
same "hand off a Scenario, let the one real editor own validation/save"
split every other GUI-vs-schema boundary in this app already uses.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import (
    QBoxLayout, QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from .. import constants
from ..schema.scenario import LIBRATION_MAX_AMPLITUDE_KM, Scenario, SimSettings
from .theme import CONTROL_HEIGHT, FORM_SPACING, SPACE, set_role
from .widgets import (PreciseDoubleSpinBox, RowHeightDelegate, layout_item_widgets, read_layout_item,
                      style_number)
from .wizard_settings import build_all_settings_pages, setting_paths, get_setting
from .wizard_settings import _MAX_HINT_CHARS, WizardField, WizardPageSpec  # noqa: F401 -- defined there (audit CQ-04)

# SpacecraftConfig.orbit.semi_major_axis_km (OrbitIC, "classical_elements")
# is measured from the central body's CENTER, while
# StationKeepingConfig.target_altitude_km is measured from its surface --
# used below for DISPLAY purposes only (showing an initial altitude in a
# spin box) -- confirmed directly against a real Basilisk build
# (simIncludeGravBody.gravBodyFactory().createEarth().radEquator ==
# 6378136.6 m). Earth-specific; fine for this first pass (every current
# station_keeping/Walker-constellation template is Earth-centered) -- a
# non-Earth central body would need this generalized if a future
# template needs it.
#
# NEVER used to compute a field's WRITE-BACK value (see
# _set_leo_altitude_km's own comment for why: '03'/'18's own
# scripts/_generate_templates.py builders hand-picked a simpler "6378.0"
# round number instead of this precise constant, so recomputing
# semi_major_axis_km from this constant on every accept() -- even with
# zero user edits -- silently drifted it by ~137 m; a real bug, caught by
# this module's own round-trip regression tests).
_EARTH_RADIUS_KM = constants.EARTH_EQUATORIAL_RADIUS_M / 1000.0  # [km] the one set (spacemissionstudio.constants)


@dataclass(frozen=True)
class TemplateWizardSpec:
    template_filename: str
    pages: list[WizardPageSpec]


def _sc(scenario: Scenario):
    """Every current wizard spec is single-spacecraft -- this is the one
    place that assumption lives, so a future multi-spacecraft template's
    spec would only need its own get/set closures, not a change here.
    """
    return scenario.spacecraft[0]


def _set_symmetric_stops(array, angle_deg: float) -> None:
    """End stops at minus and plus ``angle_deg`` (decision SAD-8)."""
    array.drive_min_angle_deg, array.drive_max_angle_deg = -angle_deg, angle_deg


def _set_all_arrays(scenario: Scenario, attribute: str, value: float) -> None:
    for array in _sc(scenario).solar_arrays:
        setattr(array, attribute, value)


def _equipment(scenario, name: str):
    """The first spacecraft's model equipment item ``name``."""
    return next(item for item in scenario.spacecraft[0].model.equipment if item.name == name)


def _planned(scenario):
    """The first planned spacecraft's planning settings (templates 35, 36)."""
    return scenario.operations.spacecraft[0]


def _set_daily_contact(scenario, minutes: float) -> None:
    for item in scenario.operations.spacecraft:
        item.max_contact_s_per_day = minutes * 60.0  # [s]


def _set_off_nadir(scenario, degrees: float) -> None:
    for target in scenario.operations.targets:
        target.max_off_nadir_deg = degrees


def _set_capacity(scenario, capacity: float) -> None:
    for station in scenario.operations.stations:
        station.capacity = int(capacity)


_SAFE_MODE_POWER = "dissipations[avionics].power_w"


def _safe_mode_case(scenario):
    """Template 33's cold safe-mode case."""
    return next(c for c in scenario.spacecraft[0].thermal.cases if c.name == "cold safe mode")


def _safe_mode_power_w(scenario) -> float:
    return float(_safe_mode_case(scenario).overrides[_SAFE_MODE_POWER])


def _set_safe_mode_power_w(scenario, value: float) -> None:
    _safe_mode_case(scenario).overrides[_SAFE_MODE_POWER] = value


def _heater(scenario, name: str):
    """Template 33's heater ``name``."""
    return next(h for h in scenario.spacecraft[0].thermal.heaters if h.name == name)


def _conductor(scenario, name: str):
    """Template 34's conductor ``name``."""
    return next(c for c in scenario.spacecraft[0].thermal.conductors if c.name == name)


_BATTERY_HEATERS = ("battery string 1 heater", "battery string 2 heater")


def _battery_heater_w(scenario) -> float:
    """Template 48's battery heaters: one power for both strings [W]."""
    return _heater(scenario, _BATTERY_HEATERS[0]).power_w


def _set_battery_heater_w(scenario, value: float) -> None:
    for name in _BATTERY_HEATERS:
        _heater(scenario, name).power_w = value


def _dissipation(scenario, name: str):
    """Template 48's dissipation ``name``."""
    return next(d for d in scenario.spacecraft[0].thermal.dissipations if d.name == name)


def _tracker_tilt_deg(scenario) -> float:
    """Template 32's st-1: how far below level its boresight looks [deg]."""
    boresight = scenario.spacecraft[0].sensors[0].mount.boresight
    return math.degrees(math.asin(-boresight[2] / math.hypot(*boresight)))


def _set_tracker_tilt_deg(scenario, value: float) -> None:
    tilt = math.radians(value)  # [rad]
    scenario.spacecraft[0].sensors[0].mount.boresight = [0.0, math.cos(tilt), -math.sin(tilt)]


def _model_part(scenario: Scenario, name: str):
    return next(part for part in _sc(scenario).model.parts if part.name == name)


# Where a template's 3D model reads its meshes: the templates' own folder
# ('43' has an imported .obj there, at a path relative to the template).
_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "scenarios" / "templates"


def _set_model_part(scenario: Scenario, name: str, change: Callable) -> None:
    """Change one part of the spacecraft's 3D model, then write what the
    model derives (mass, center of mass, inertia, facets) back into the
    spacecraft, as the 3D model editor's OK does. Mesh parts are read from
    the templates' folder, where the template's relative mesh path points."""
    from ..model3d import model as model3d

    change(_model_part(scenario, name))
    model3d.apply(_sc(scenario), model3d.derive(_sc(scenario).model, _TEMPLATES_DIR),
                  orbit_only=scenario.simulation_mode == "orbit_only")


def _set_part_x(part, value: float) -> None:
    part.position_b_m = [value, *part.position_b_m[1:]]


def _rw_max_momentum(scenario: Scenario) -> float:
    return float(_sc(scenario).actuators[0].params["maxMomentum"])


def _set_rw_max_momentum(scenario: Scenario, value: float) -> None:
    # Applied uniformly to every reaction wheel -- '07's own four wheels
    # are built symmetrically (a pyramid of spin axes, identical
    # maxMomentum), and keeping them identical here avoids the wizard
    # silently creating an asymmetric wheel set a user never asked for.
    for actuator in _sc(scenario).actuators:
        if actuator.kind == "reaction_wheel":
            actuator.params["maxMomentum"] = value


def _thermal_sensor(scenario: Scenario):
    # Found by kind, not a fixed index -- '20' has 4 sensors (star_tracker/
    # imu/coarse_sun_sensor/thermal, in that order), so sensors[3] would
    # work today but silently break if that order ever changed.
    return next(s for s in _sc(scenario).sensors if s.kind == "thermal")


def _rw_with_motor_thermal(scenario: Scenario):
    # Found by which wheel actually has the motor_thermal_* group set --
    # '20' deliberately configures it on only ONE of its three wheels (see
    # that template's own description), so this must not just be
    # actuators[0].
    return next(a for a in _sc(scenario).actuators
                if a.kind == "reaction_wheel" and "motor_thermal_initial_temp_c" in a.params)


def _leo_altitude_km(scenario: Scenario) -> float:
    return float(_sc(scenario).station_keeping.target_altitude_km)


def _set_leo_altitude_km(scenario: Scenario, value: float) -> None:
    sc = _sc(scenario)
    # Derives the radius offset from this scenario's OWN current
    # (pre-edit) semi_major_axis_km/target_altitude_km, rather than
    # applying _EARTH_RADIUS_KM fresh -- '18's own
    # scripts/_generate_templates.py builder used a simpler "6378.0"
    # round number, not that precise constant, so applying the constant
    # directly here silently drifted semi_major_axis_km by ~137 m on
    # EVERY accept(), even with zero edits (a real bug, caught by this
    # module's own round-trip regression tests). Reading both fields
    # before mutating either preserves whatever offset the template was
    # actually built with, exactly, regardless of which convention it
    # happens to use.
    radius_offset_km = sc.orbit.semi_major_axis_km - sc.station_keeping.target_altitude_km
    sc.station_keeping.target_altitude_km = value
    sc.orbit.semi_major_axis_km = value + radius_offset_km


def _follower(scenario: Scenario):
    """'05's own two-spacecraft template -- the one with phasing_keeping
    (always paired with its own station_keeping -- see
    PhasingKeepingConfig's own docstring) is the one every wizard field
    for this template targets; 'chief-1' has neither.
    """
    return next(sc for sc in scenario.spacecraft if sc.phasing_keeping is not None)


def _walker_altitude_km(scenario: Scenario) -> float:
    return float(scenario.spacecraft[0].orbit.semi_major_axis_km - _EARTH_RADIUS_KM)


def _set_walker_altitude_km(scenario: Scenario, value: float) -> None:
    # Applied uniformly to EVERY generated satellite -- a real Walker
    # constellation shares one altitude/inclination across every plane
    # and satellite by construction (engine.constellation.
    # generate_walker_constellation), only RAAN/mean-anomaly differ
    # between them, so this preserves that shared-altitude invariant
    # rather than making one satellite's orbit inconsistent with the rest.
    for sc in scenario.spacecraft:
        sc.orbit.semi_major_axis_km = value + _EARTH_RADIUS_KM


def _walker_inclination_deg(scenario: Scenario) -> float:
    return float(scenario.spacecraft[0].orbit.inclination_deg)


def _set_walker_inclination_deg(scenario: Scenario, value: float) -> None:
    for sc in scenario.spacecraft:
        sc.orbit.inclination_deg = value


def _thruster_max_thrust(scenario: Scenario) -> float:
    return float(_sc(scenario).actuators[0].params["MaxThrust"])


def _set_thruster_max_thrust(scenario: Scenario, value: float) -> None:
    # Applied uniformly to every thruster -- same "keep a symmetric
    # hardware layout symmetric" reasoning as _set_rw_max_momentum above.
    for actuator in _sc(scenario).actuators:
        if actuator.kind == "thruster":
            actuator.params["MaxThrust"] = value


def _css_fov_deg(scenario: Scenario) -> float:
    return float(_sc(scenario).sensors[0].params["fov_deg"])


def _set_css_fov_deg(scenario: Scenario, value: float) -> None:
    for sensor in _sc(scenario).sensors:
        if sensor.kind == "coarse_sun_sensor":
            sensor.params["fov_deg"] = value


# Matches scripts/_generate_templates.py's own "_RPM_TO_RAD_S = math.pi
# / 30.0" exactly -- name, value, AND operation direction (that script
# always MULTIPLIES by this to go RPM -> rad/s). _wheel_bias_rpm's get()
# below divides by this SAME constant (never a separately-precomputed
# reciprocal, e.g. "30.0 / math.pi") specifically so a true no-op
# round-trip (rpm = rad_s / _RPM_TO_RAD_S; rad_s_back = rpm *
# _RPM_TO_RAD_S) is bit-exact, not just numerically close -- confirmed
# directly: using a separately-precomputed reciprocal instead left a
# ~7e-15 (a few ULP) discrepancy after one round trip, invisible at this
# field's own display precision but caught by this module's own
# byte-for-byte round-trip regression tests (a real bug, now fixed).
_RPM_TO_RAD_S = math.pi / 30.0


def _wheel_bias_rpm(index: int):
    """One of '13's 4 wheel_speed_biases_rad_s entries, exposed in RPM
    (matching the template's own docstring, which always talks about
    "800/600/400/200 RPM", never the underlying rad/s) -- a closure
    factory (not 4 hand-written functions) since all 4 fields share the
    identical get/set shape, differing only by list index.
    """
    def get(scenario: Scenario) -> float:
        return _sc(scenario).magnetic_momentum_management.wheel_speed_biases_rad_s[index] / _RPM_TO_RAD_S

    def set_(scenario: Scenario, value: float) -> None:
        biases = _sc(scenario).magnetic_momentum_management.wheel_speed_biases_rad_s
        biases[index] = value * _RPM_TO_RAD_S

    return get, set_


def _array_facets(scenario: Scenario):
    """'21's solar-array facets (front and back) on BOTH spacecraft: the
    two are copies, so an array change keeps the comparison fair."""
    return [f for sc in scenario.spacecraft for f in sc.facets if f.name.startswith("array")]


def _set_array_offset_y(scenario: Scenario, value: float) -> None:
    for facet in _array_facets(scenario):
        facet.location_b[1] = value


def _set_array_area(scenario: Scenario, value: float) -> None:
    for facet in _array_facets(scenario):
        facet.area_m2 = value


def _set_rod_dipole(scenario: Scenario, value: float) -> None:
    for sc in scenario.spacecraft:
        for actuator in sc.actuators:
            if actuator.kind == "magnetic_torque_rod":
                actuator.params["max_dipole_a_m2"] = value


def _rod_dipole(scenario: Scenario) -> float:
    return float(next(a.params["max_dipole_a_m2"] for sc in scenario.spacecraft for a in sc.actuators
                      if a.kind == "magnetic_torque_rod"))


def _set_geo_slot_longitude(scenario: Scenario, value: float) -> None:
    """Moves '03's slot AND its starting point: a slot change with the
    satellite left behind would read as a huge drift to correct."""
    sc = _sc(scenario)
    shift = value - sc.geo_station_keeping.target_longitude_deg  # [deg]
    sc.geo_station_keeping.target_longitude_deg = value
    sc.orbit.true_anomaly_deg = (sc.orbit.true_anomaly_deg + shift) % 360.0


def _wheel_omega_rpm(index: int):
    """One of '12's 4 reaction wheels' own initial Omega (RPM, matching
    simIncludeRW.py's own units for this parameter directly, unlike '13's
    biases above) -- same closure-factory reasoning as _wheel_bias_rpm.
    """
    def get(scenario: Scenario) -> float:
        return float(_sc(scenario).actuators[index].params.get("Omega", 0.0))

    def set_(scenario: Scenario, value: float) -> None:
        _sc(scenario).actuators[index].params["Omega"] = value

    return get, set_


def _maneuver_command(scenario: Scenario):
    return next(c for c in scenario.mission_sequence if c.kind == "maneuver")


def _coast_command(scenario: Scenario, label_substring: str):
    return next(c for c in scenario.mission_sequence if c.kind == "propagate" and label_substring in (c.label or ""))


def _lambert_command(scenario: Scenario):
    return next(c for c in scenario.mission_sequence if c.kind == "lambert_transfer")


def _lambert_coast_command(scenario: Scenario):
    """The coast to arrival: the first propagate AFTER the transfer burn
    (the template also coasts to the burn point before it)."""
    sequence = scenario.mission_sequence
    after_burn = sequence[sequence.index(_lambert_command(scenario)) + 1:]
    return next(c for c in after_burn if c.kind == "propagate")


def _lambert_target_range_m(scenario: Scenario) -> float:
    return abs(_lambert_command(scenario).params["target_position_m"][0])


def _set_lambert_target_range_m(scenario: Scenario, value: float) -> None:
    # target_position_m is along -X only in this template (see its own
    # build script) -- preserves that direction, only the magnitude
    # (range from the central body's center) is this field's own concern.
    _lambert_command(scenario).params["target_position_m"][0] = -value


def _lambert_tof_s(scenario: Scenario) -> float:
    return float(_lambert_command(scenario).params["time_of_flight_s"])


def _set_lambert_tof_s(scenario: Scenario, value: float) -> None:
    # The coast-to-arrival propagate command's own duration_days must
    # stay in lockstep with time_of_flight_s, or the template's own
    # "after transfer" report would snapshot the state at the WRONG
    # time -- not actually at the arrival point lambert_transfer solved
    # for, silently breaking this template's entire "lands almost
    # exactly at target_position_m" lesson.
    _lambert_command(scenario).params["time_of_flight_s"] = value
    _lambert_coast_command(scenario).params["duration_days"] = value / 86400.0


def _set_sun_synchronous_semi_major_axis(scenario: Scenario, value: float) -> None:
    # The starter orbits ('22', '25') are Sun-synchronous: a new size keeps
    # them so, with the inclination recomputed for it (engine.orbit_design,
    # the same function the generator uses, so an unedited value
    # reproduces the template exactly).
    from ..engine.orbit_design import sun_synchronous_inclination_deg

    from datetime import UTC, datetime

    from ..schema.scenario import ValueMark, put_value_marks

    sc = _sc(scenario)
    orbit = sc.orbit
    orbit.semi_major_axis_km = value
    orbit.inclination_deg = sun_synchronous_inclination_deg(value, orbit.eccentricity)
    # Marked computed (Phase 5b): the editor shows it so, until it is edited.
    scenario.value_marks = put_value_marks(scenario.value_marks, [ValueMark(
        f"spacecraft[{sc.name}].orbit.inclination_deg", "computed", orbit.inclination_deg,
        f"Sun-synchronous inclination at a = {value:g} km, e = {orbit.eccentricity:g} (engine.orbit_design), "
        "set by the template's wizard", time_utc=datetime.now(UTC).isoformat(timespec="seconds"))])


def _orbit_element_spread(key: str):
    """Get/set for one element of '25's orbit-element dispersion."""
    def dispersion(scenario: Scenario):
        return next(d for d in scenario.monte_carlo.dispersions if d.quantity == "orbit_elements")

    def get(scenario: Scenario) -> float:
        return float(dispersion(scenario).element_spread[key])

    def set_(scenario: Scenario, value: float) -> None:
        dispersion(scenario).element_spread[key] = value

    return get, set_


def _drag_coeff_bound(index: int):
    """Get/set for the low (0) or high (1) end of '25's drag-coefficient dispersion."""
    def dispersion(scenario: Scenario):
        return next(d for d in scenario.monte_carlo.dispersions if d.quantity == "drag_coeff")

    def get(scenario: Scenario) -> float:
        return float(dispersion(scenario).bounds[index])

    def set_(scenario: Scenario, value: float) -> None:
        dispersion(scenario).bounds[index] = value

    return get, set_


def _dry_mass_spread():
    """Get/set for the 1-sigma of '37's dry-mass dispersion [kg]."""
    def dispersion(scenario: Scenario):
        return next(d for d in scenario.monte_carlo.dispersions if d.quantity == "dry_mass_kg")

    def get(scenario: Scenario) -> float:
        return float(dispersion(scenario).std_deviation)

    def set_(scenario: Scenario, value: float) -> None:
        dispersion(scenario).std_deviation = value

    return get, set_


def _requirement_limit(name: str):
    """Get/set for the "at least" limit of '37's requirement ``name``."""
    def requirement(scenario: Scenario):
        return next(r for r in scenario.monte_carlo.requirements if r.name == name)

    def get(scenario: Scenario) -> float:
        return float(requirement(scenario).at_least)

    def set_(scenario: Scenario, value: float) -> None:
        requirement(scenario).at_least = value

    return get, set_


def _final_coast_command(scenario: Scenario):
    return scenario.mission_sequence[-1]


def _sun_synchronous_orbit_page(intro: str) -> WizardPageSpec:
    return WizardPageSpec(
        title="Orbit",
        intro=intro,
        fields=[
            WizardField(
                "Semi-major axis", "Orbit size: Earth's radius (6378 km) plus the altitude. The "
                "inclination follows, so the orbit stays Sun-synchronous.",
                lambda s: _sc(s).orbit.semi_major_axis_km, _set_sun_synchronous_semi_major_axis,
                6578.0, 8378.0, decimals=1, step=10.0, suffix=" km",
                hint="6378 km + altitude; stays Sun-synchronous",
            ),
        ],
    )


def _roe_helix(scenario: Scenario):
    """'29's second target, the helix (``RoeTargetConfig``)."""
    follower = next(sc for sc in scenario.spacecraft if sc.roe_formation is not None)
    return follower.roe_formation.targets[1]


def _set_roe_helix(scenario: Scenario, index: int, value: float) -> None:
    _roe_helix(scenario).roe_m[index] = value


def _camera(scenario: Scenario):
    """'30's camera (``OpticalNavigationConfig``)."""
    return next(sc for sc in scenario.spacecraft if sc.optical_navigation is not None).optical_navigation


def _landmark_camera(scenario: Scenario):
    """'31's landmark camera (``LandmarkNavigationConfig``)."""
    return next(sc for sc in scenario.spacecraft if sc.landmark_navigation is not None).landmark_navigation


def _duration_page(intro: str, maximum_days: float) -> WizardPageSpec:
    return WizardPageSpec(
        title="Simulation length",
        intro=intro,
        fields=[
            WizardField(
                "Duration", "Total simulated time.",
                lambda s: s.sim_settings.duration_days,
                lambda s, v: setattr(s.sim_settings, "duration_days", v),
                0.1, maximum_days, decimals=2, step=1.0, suffix=" days", hint="Total simulated time",
            ),
        ],
    )


def _spacecraft(name: str):
    """A multi-spacecraft template's spacecraft by name ('39', '40')."""
    return lambda scenario: next(sc for sc in scenario.spacecraft if sc.name == name)


def _state_apsides_km(scenario: Scenario) -> tuple[float, float]:
    """'39''s state-sat: perigee and apogee altitudes [km] of its Cartesian
    state, from its energy and angular momentum."""
    import numpy as np

    from .. import constants

    orbit = _spacecraft("state-sat")(scenario).orbit
    mu = constants.EARTH_GM_M3_S2 / 1e9  # [km^3/s^2]
    r, v = np.array(orbit.position_km, float), np.array(orbit.velocity_km_s, float)
    a = 1.0 / (2.0 / np.linalg.norm(r) - v @ v / mu)  # [km]
    e = float(np.linalg.norm(np.cross(v, np.cross(r, v)) / mu - r / np.linalg.norm(r)))
    radius = constants.EARTH_EQUATORIAL_RADIUS_M / 1e3  # [km]
    return a * (1.0 - e) - radius, a * (1.0 + e) - radius


def _state_apsis(index: int):
    """Get/set for '39''s state-sat perigee (0) or apogee (1) altitude [km]:
    the new state is the perigee of that orbit, in the direction of the
    present position and in the present plane (vis-viva speed)."""
    def get(scenario: Scenario) -> float:
        return float(_state_apsides_km(scenario)[index])

    def set_(scenario: Scenario, value: float) -> None:
        import numpy as np

        from .. import constants

        apsides = list(_state_apsides_km(scenario))
        apsides[index] = value
        perigee_km, apogee_km = min(apsides), max(apsides)
        orbit = _spacecraft("state-sat")(scenario).orbit
        r, v = np.array(orbit.position_km, float), np.array(orbit.velocity_km_s, float)
        radial = r / np.linalg.norm(r)
        normal = np.cross(r, v) / np.linalg.norm(np.cross(r, v))
        radius = constants.EARTH_EQUATORIAL_RADIUS_M / 1e3  # [km]
        mu = constants.EARTH_GM_M3_S2 / 1e9  # [km^3/s^2]
        r_p, a = radius + perigee_km, radius + (perigee_km + apogee_km) / 2.0  # [km]
        speed = np.sqrt(mu * (2.0 / r_p - 1.0 / a))  # [km/s]
        orbit.position_km = [round(float(x), 3) for x in r_p * radial]
        orbit.velocity_km_s = [round(float(x), 6) for x in speed * np.cross(normal, radial)]

    return get, set_


def _navigation_bound(attribute: str):
    """Get/set for one bound of '41''s navigation error; its step stays
    a tenth of the bound or less, as the template's."""
    def get(scenario: Scenario) -> float:
        return float(getattr(_sc(scenario).navigation_error, attribute))

    def set_(scenario: Scenario, value: float) -> None:
        errors = _sc(scenario).navigation_error
        setattr(errors, attribute, value)
        step = attribute.replace("_bound_", "_step_")
        setattr(errors, step, min(getattr(errors, step), value / 10.0))

    return get, set_


def _dispersion_value(quantity: str, attribute: str, index: int | None = None):
    """Get/set for one number of '44''s dispersion of ``quantity``: an
    attribute (``std_deviation``) or one end of its ``bounds``."""
    def dispersion(scenario: Scenario):
        return next(d for d in scenario.monte_carlo.dispersions if d.quantity == quantity)

    def get(scenario: Scenario) -> float:
        value = getattr(dispersion(scenario), attribute)
        return float(value if index is None else value[index])

    def set_(scenario: Scenario, value: float) -> None:
        if index is None:
            setattr(dispersion(scenario), attribute, value)
        else:
            getattr(dispersion(scenario), attribute)[index] = value

    return get, set_


_T46_CONDITION_NUMBER = re.compile(r"[-+]?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?$")


def _raise_conditions(scenario: Scenario) -> list:
    """'46''s while and if commands, whose conditions end in the target altitude [m]."""
    return [c for c in scenario.mission_sequence if c.kind in ("while", "if")]


def _raise_target_km(scenario: Scenario) -> float:
    match = _T46_CONDITION_NUMBER.search(_raise_conditions(scenario)[0].params["condition"].strip())
    return float(match.group()) / 1000.0


def _set_raise_target_km(scenario: Scenario, value: float) -> None:
    """The same target in the while (fire while below) and in the if (check
    it was reached), in metres."""
    for command in _raise_conditions(scenario):
        condition = command.params["condition"].strip()
        command.params["condition"] = _T46_CONDITION_NUMBER.sub(f"{value * 1000.0:.1f}", condition)


def _thruster_on(scenario: Scenario):
    return next(c for c in scenario.mission_sequence if c.kind == "assignment" and c.params["value"] > 0.0)


def _set_raise_thrust_mn(scenario: Scenario, value: float) -> None:
    """'46''s thrust: the "Thruster on" assignment and the thruster's own setting."""
    _thruster_on(scenario).params["value"] = value / 1000.0
    _sc(scenario).constant_thrust.thrust_n = value / 1000.0


def _faulty_sensor(name: str):
    """'47''s faulty-sat sensor ``name``."""
    return lambda scenario: next(s for s in _spacecraft("faulty-sat")(scenario).sensors if s.name == name)


def _link(scenario, name: str):
    """The link ``name`` of ``scenario`` ('49')."""
    return next(link for link in scenario.links if link.name == name)


def _short_duration_page(intro: str) -> WizardPageSpec:
    """A simulation length for a run under the usual page's 0.1 day ('41')."""
    return WizardPageSpec(
        title="Simulation length",
        intro=intro,
        fields=[
            WizardField(
                "Duration", "Total simulated time.",
                lambda s: s.sim_settings.duration_days,
                lambda s, v: setattr(s.sim_settings, "duration_days", v),
                0.01, 1.0, decimals=3, step=0.01, suffix=" days", hint="Total simulated time",
            ),
        ],
    )


_SPECS: dict[str, TemplateWizardSpec] = {
    "03_geo_station_keeping.json": TemplateWizardSpec(
        template_filename="03_geo_station_keeping.json",
        pages=[
            WizardPageSpec(
                title="Slot and boxes",
                intro="Where the satellite is kept, and how tightly.",
                fields=[
                    WizardField(
                        "Target longitude", "The slot's east longitude. The satellite starts there too.",
                        lambda s: _sc(s).geo_station_keeping.target_longitude_deg, _set_geo_slot_longitude,
                        -180.0, 360.0, decimals=2, step=5.0, suffix=" deg",
                        hint="Near 75 E or 255 E (stable points) burns are rare",
                    ),
                    WizardField(
                        "Longitude box", "Half-width of the east-west box around the slot.",
                        lambda s: _sc(s).geo_station_keeping.longitude_deadband_deg,
                        lambda s, v: setattr(_sc(s).geo_station_keeping, "longitude_deadband_deg", v),
                        0.01, 5.0, decimals=3, step=0.01, suffix=" deg",
                        hint="Smaller = more frequent east-west burns",
                    ),
                    WizardField(
                        "Inclination limit", "A north-south burn fires when the inclination passes this.",
                        lambda s: _sc(s).geo_station_keeping.inclination_max_deg,
                        lambda s, v: setattr(_sc(s).geo_station_keeping, "inclination_max_deg", v),
                        0.01, 10.0, decimals=3, step=0.01, suffix=" deg",
                        hint="Smaller = more frequent north-south burns",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Thruster and propellant",
                intro="One chemical thruster set for both kinds of burn.",
                fields=[
                    WizardField(
                        "Thrust", "Each burn's thrust.",
                        lambda s: _sc(s).geo_station_keeping.thrust_n,
                        lambda s, v: setattr(_sc(s).geo_station_keeping, "thrust_n", v),
                        0.01, 100.0, decimals=3, step=0.5, suffix=" N",
                    ),
                    WizardField(
                        "Specific impulse", "Higher uses less propellant for the same delta-V.",
                        lambda s: _sc(s).geo_station_keeping.isp_s,
                        lambda s, v: setattr(_sc(s).geo_station_keeping, "isp_s", v),
                        50.0, 5000.0, decimals=0, step=10.0, suffix=" s", hint="Higher uses less propellant",
                    ),
                    WizardField(
                        "Propellant", "Propellant on board at the start.",
                        lambda s: _sc(s).geo_station_keeping.propellant_kg,
                        lambda s, v: setattr(_sc(s).geo_station_keeping, "propellant_kg", v),
                        0.1, 1000.0, decimals=2, step=5.0, suffix=" kg",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Longer runs show more correction burns.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 3650.0, decimals=2, step=1.0, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "18_leo_station_keeping.json": TemplateWizardSpec(
        template_filename="18_leo_station_keeping.json",
        pages=[
            WizardPageSpec(
                title="Orbit altitude",
                intro='Lower means more drag and more frequent corrections: the biggest setting here.',
                fields=[
                    WizardField(
                        "Altitude", "Target (and starting) altitude above the Earth's surface.",
                        _leo_altitude_km, _set_leo_altitude_km,
                        200.0, 2000.0, decimals=1, step=10.0, suffix=" km",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Spacecraft drag properties",
                intro="How much drag force the satellite's own shape/mass produces.",
                fields=[
                    WizardField(
                        "Drag area", "Cross-sectional area exposed to the atmosphere.",
                        lambda s: _sc(s).drag_area_m2,
                        lambda s, v: setattr(_sc(s), "drag_area_m2", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" m^2",
                    ),
                    WizardField(
                        "Drag coefficient", "A dimensionless shape factor – most satellites fall "
                        "between about 2.0 and 2.5.",
                        lambda s: _sc(s).drag_coeff,
                        lambda s, v: setattr(_sc(s), "drag_coeff", v),
                        1.0, 4.0, decimals=2, step=0.1, hint='Shape factor; most satellites are 2.0 to 2.5',
                    ),
                ],
            ),
            WizardPageSpec(
                title="Station-keeping controller",
                intro="How aggressively the deadband thruster corrects altitude decay.",
                fields=[
                    WizardField(
                        "Deadband", "How far the satellite may decay below target altitude before a "
                        "correction burn starts – tighter means more frequent, smaller burns.",
                        lambda s: _sc(s).station_keeping.deadband_km,
                        lambda s, v: setattr(_sc(s).station_keeping, "deadband_km", v),
                        0.05, 50.0, decimals=2, step=0.1, suffix=" km",
                        hint="Decay allowed before a burn; smaller = more, smaller burns",
                    ),
                    WizardField(
                        "Thrust", "The station-keeping thruster's thrust magnitude.",
                        lambda s: _sc(s).station_keeping.thrust_n,
                        lambda s, v: setattr(_sc(s).station_keeping, "thrust_n", v),
                        0.001, 10.0, decimals=3, step=0.01, suffix=" N",
                    ),
                    WizardField(
                        "Specific impulse", "Thruster efficiency – higher uses less propellant per "
                        "unit of delta-V.",
                        lambda s: _sc(s).station_keeping.isp_s,
                        lambda s, v: setattr(_sc(s).station_keeping, "isp_s", v),
                        50.0, 5000.0, decimals=0, step=50.0, suffix=" s", hint='Higher uses less propellant',
                    ),
                    WizardField(
                        "Propellant budget", "Total propellant available for station-keeping over the run.",
                        lambda s: _sc(s).station_keeping.propellant_kg,
                        lambda s, v: setattr(_sc(s).station_keeping, "propellant_kg", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" kg",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Longer runs show more cumulative decay.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 365.0, decimals=2, step=1.0, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "07_attitude_pointing_with_adcs_hardware.json": TemplateWizardSpec(
        template_filename="07_attitude_pointing_with_adcs_hardware.json",
        pages=[
            WizardPageSpec(
                title="Reaction wheels",
                intro="Applied to all four (identical, pyramid-mounted) wheels together.",
                fields=[
                    WizardField(
                        "Max momentum", "Each wheel's momentum storage capacity before it saturates "
                        "and needs desaturating.",
                        _rw_max_momentum, _set_rw_max_momentum,
                        1.0, 1000.0, decimals=1, step=10.0, suffix=" N*m*s",
                        hint="Momentum each wheel stores before it saturates",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Power budget",
                intro="The solar array and battery backing this spacecraft's power draw.",
                fields=[
                    WizardField(
                        "Panel area", "Total solar panel area.",
                        lambda s: _sc(s).power.panel_area_m2,
                        lambda s, v: setattr(_sc(s).power, "panel_area_m2", v),
                        0.01, 50.0, decimals=2, step=0.1, suffix=" m^2",
                    ),
                    WizardField(
                        "Battery capacity", "Total energy storage.",
                        lambda s: _sc(s).power.battery_capacity_wh,
                        lambda s, v: setattr(_sc(s).power, "battery_capacity_wh", v),
                        1.0, 10000.0, decimals=1, step=10.0, suffix=" W*hr",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.001, 365.0, decimals=4, step=0.01, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "56_flight_software_modes_with_cfs.json": TemplateWizardSpec(
        template_filename="56_flight_software_modes_with_cfs.json",
        pages=[
            WizardPageSpec(
                title="Mode changes",
                intro="The battery decides when the flight software turns the solar cells to the Sun.",
                fields=[
                    WizardField(
                        "Charge below", "Battery charge at which the satellite turns its cells to the Sun.",
                        lambda s: _sc(s).flight_software.transitions[0].value * 100.0,
                        lambda s, v: setattr(_sc(s).flight_software.transitions[0], "value", v / 100.0),
                        1.0, 99.0, decimals=1, step=1.0, suffix=" %", hint="It starts at 51 %",
                    ),
                    WizardField(
                        "Back to nadir above", "Battery charge at which it turns its camera back to the ground.",
                        lambda s: _sc(s).flight_software.transitions[1].value * 100.0,
                        lambda s, v: setattr(_sc(s).flight_software.transitions[1], "value", v / 100.0),
                        1.0, 99.0, decimals=1, step=1.0, suffix=" %", hint="Higher: fewer changes",
                    ),
                ],
            ),
            _short_duration_page("A run with cFS takes as long as its simulated time."),
        ],
    ),
    "58_flight_software_in_c.json": TemplateWizardSpec(
        template_filename="58_flight_software_in_c.json",
        pages=[
            WizardPageSpec(
                title="Tumble after the separation",
                intro="The C code stops this turn with the torque rods. Create its files after this, in Software › "
                      "Firmware.",
                fields=[
                    *[WizardField(
                        f"Rate about {axis}", f"The body's rate about its {axis} axis at the start.",
                        lambda s, i=i: math.degrees(_sc(s).omega_bn_b_init_rad_s[i]),
                        lambda s, v, i=i: _sc(s).omega_bn_b_init_rad_s.__setitem__(i, math.radians(v)),
                        -10.0, 10.0, decimals=2, step=0.5, suffix=" deg/s", hint="Faster: a longer detumble",
                    ) for i, axis in enumerate("XYZ")],
                    WizardField(
                        "Largest rod dipole", "The largest magnetic dipole of each torque rod.",
                        lambda s: next(a for a in _sc(s).actuators
                                       if a.kind == "magnetic_torque_rod").params["max_dipole_a_m2"],
                        lambda s, v: [a.params.update(max_dipole_a_m2=v) for a in _sc(s).actuators
                                      if a.kind == "magnetic_torque_rod"],
                        1.0, 200.0, decimals=1, step=5.0, suffix=" A·m²", hint="Larger: a shorter detumble",
                    ),
                ],
            ),
        ],
    ),
    "57_rate_limited_turn_with_a_steering_law.json": TemplateWizardSpec(
        template_filename="57_rate_limited_turn_with_a_steering_law.json",
        pages=[
            WizardPageSpec(
                title="Turn to the Sun",
                intro="The steering law turns each body axis no faster than this.",
                fields=[
                    WizardField(
                        "Largest rate", "The steering law's largest rate about each body axis.",
                        lambda s: math.degrees(_sc(s).flight_software.chain[0].params["omega_max"]),
                        lambda s, v: _sc(s).flight_software.chain[0].params.update(omega_max=math.radians(v)),
                        0.01, 10.0, decimals=3, step=0.05, suffix=" deg/s", hint="Smaller: a slower turn",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.001, 365.0, decimals=4, step=0.01, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "01_two_body_circular_orbit.json": TemplateWizardSpec(
        template_filename="01_two_body_circular_orbit.json",
        pages=[
            WizardPageSpec(
                title="Orbit",
                intro="The basic two-body orbit this whole template is about.",
                fields=[
                    WizardField(
                        "Semi-major axis", "Higher means a slower, longer-period orbit (Kepler's third law).",
                        lambda s: _sc(s).orbit.semi_major_axis_km,
                        lambda s, v: setattr(_sc(s).orbit, "semi_major_axis_km", v),
                        6500.0, 100000.0, decimals=1, step=100.0, suffix=" km",
                        hint="Higher = slower, longer-period orbit",
                    ),
                    WizardField(
                        "Inclination", "Watch the orbit tilt in Results › 3D View.",
                        lambda s: _sc(s).orbit.inclination_deg,
                        lambda s, v: setattr(_sc(s).orbit, "inclination_deg", v),
                        0.0, 180.0, decimals=2, step=1.0, suffix=" deg",
                    ),
                    WizardField(
                        "Eccentricity", "0 is circular – see '02' for a non-circular example.",
                        lambda s: _sc(s).orbit.eccentricity,
                        lambda s, v: setattr(_sc(s).orbit, "eccentricity", v),
                        0.0, 0.9, decimals=4, step=0.01, hint='0 is circular',
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.01, 365.0, decimals=2, step=0.5, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "02_elliptical_orbit_with_perturbations.json": TemplateWizardSpec(
        template_filename="02_elliptical_orbit_with_perturbations.json",
        pages=[
            WizardPageSpec(
                title="Orbit",
                intro="The eccentric (GTO-like) orbit J2/third-body precession acts on.",
                fields=[
                    WizardField(
                        "Semi-major axis", "Higher means a slower, longer-period orbit.",
                        lambda s: _sc(s).orbit.semi_major_axis_km,
                        lambda s, v: setattr(_sc(s).orbit, "semi_major_axis_km", v),
                        6500.0, 100000.0, decimals=1, step=500.0, suffix=" km",
                    ),
                    WizardField(
                        "Eccentricity", "How elongated the orbit is – 0.7 here is a real GTO-like value.",
                        lambda s: _sc(s).orbit.eccentricity,
                        lambda s, v: setattr(_sc(s).orbit, "eccentricity", v),
                        0.0, 0.95, decimals=4, step=0.01, hint='How elongated; 0.7 is GTO-like',
                    ),
                    WizardField(
                        "Inclination", "The orbit plane's tilt from the equator.",
                        lambda s: _sc(s).orbit.inclination_deg,
                        lambda s, v: setattr(_sc(s).orbit, "inclination_deg", v),
                        0.0, 180.0, decimals=2, step=1.0, suffix=" deg",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Gravity fidelity",
                intro="How much of Earth's own non-spherical gravity to model.",
                fields=[
                    WizardField(
                        "Spherical-harmonics degree", "0 is the perturbation-free point-mass case "
                        "(compare against this template's own precession lesson); this template ships at 10.",
                        lambda s: float(s.gravity.central_body_degree),
                        lambda s, v: setattr(s.gravity, "central_body_degree", int(round(v))),
                        0.0, 20.0, decimals=0, step=2.0, hint='0 = point mass (no J2); this template uses 10',
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Longer runs make the J2 and third-body precession more visible.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 30.0, decimals=2, step=0.5, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "04_walker_constellation.json": TemplateWizardSpec(
        template_filename="04_walker_constellation.json",
        pages=[
            WizardPageSpec(
                title="Constellation geometry",
                intro="Applied to every satellite. Change the satellite count with Generate Walker constellation.",
                fields=[
                    WizardField(
                        "Altitude", "Every satellite's shared orbital altitude above Earth's surface.",
                        _walker_altitude_km, _set_walker_altitude_km,
                        # decimals=4, not 1: this field is DERIVED
                        # (semi_major_axis_km minus _EARTH_RADIUS_KM, see
                        # that constant's own comment) -- at decimals=1
                        # the spin box rounds away the sub-meter
                        # remainder from that subtraction, so even an
                        # unedited round-trip silently drifted
                        # semi_major_axis_km by ~0.4 m (a real bug,
                        # caught by this module's own round-trip
                        # regression tests). _EARTH_RADIUS_KM is
                        # Basilisk's own precise earth.radEquator, so at
                        # decimals=4 this template's own 700 km altitude
                        # now displays as a clean "700.0000", not
                        # "700.0004".
                        200.0, 2000.0, decimals=4, step=10.0, suffix=" km",
                        hint="Above the surface, shared by every satellite",
                    ),
                    WizardField(
                        "Inclination", "Every satellite's shared orbit-plane tilt from the equator.",
                        _walker_inclination_deg, _set_walker_inclination_deg,
                        0.0, 180.0, decimals=2, step=1.0, suffix=" deg",
                        hint="Orbit tilt, shared by every satellite",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 30.0, decimals=2, step=0.5, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "05_formation_flying_phasing.json": TemplateWizardSpec(
        template_filename="05_formation_flying_phasing.json",
        pages=[
            WizardPageSpec(
                title="Formation geometry",
                intro='How far ahead of chief-1 the follower holds station, along-track.',
                fields=[
                    WizardField(
                        "Target separation", "The along-track distance follower-1 holds ahead of chief-1. "
                        "Always positive: the follower leads.",
                        lambda s: _follower(s).phasing_keeping.target_separation_km[0],
                        lambda s, v: _follower(s).phasing_keeping.target_separation_km.__setitem__(0, v),
                        1.0, 1000.0, decimals=2, step=5.0, suffix=" km",
                        hint="Distance the follower holds ahead of the chief",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Station-keeping controller",
                intro="follower-1's altitude-holding burns, which phasing needs.",
                fields=[
                    WizardField(
                        "Deadband", "How far 'follower-1' may decay below target altitude before a "
                        "correction burn starts.",
                        lambda s: _follower(s).station_keeping.deadband_km,
                        lambda s, v: setattr(_follower(s).station_keeping, "deadband_km", v),
                        0.05, 50.0, decimals=2, step=0.1, suffix=" km",
                        hint="Decay allowed before a correction burn",
                    ),
                    WizardField(
                        "Thrust", "The station-keeping thruster's thrust magnitude.",
                        lambda s: _follower(s).station_keeping.thrust_n,
                        lambda s, v: setattr(_follower(s).station_keeping, "thrust_n", v),
                        0.001, 10.0, decimals=3, step=0.01, suffix=" N",
                    ),
                    WizardField(
                        "Specific impulse", "Thruster efficiency – higher uses less propellant per "
                        "unit of delta-V.",
                        lambda s: _follower(s).station_keeping.isp_s,
                        lambda s, v: setattr(_follower(s).station_keeping, "isp_s", v),
                        50.0, 5000.0, decimals=0, step=50.0, suffix=" s", hint='Higher uses less propellant',
                    ),
                    WizardField(
                        "Propellant budget", "Total propellant available, shared between "
                        "station-keeping and phasing burns.",
                        lambda s: _follower(s).station_keeping.propellant_kg,
                        lambda s, v: setattr(_follower(s).station_keeping, "propellant_kg", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" kg",
                        hint="Shared by station-keeping and phasing burns",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        # upper bound matches SimSettings._MAX_DURATION_DAYS; past
                        # 100 days the run is split into segments (engine/long_run.py)
                        0.1, SimSettings._MAX_DURATION_DAYS, decimals=2, step=1.0, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "06_attitude_pointing_basic.json": TemplateWizardSpec(
        template_filename="06_attitude_pointing_basic.json",
        pages=[
            WizardPageSpec(
                title="Initial attitude tip",
                intro='The starting error the controller removes.',
                fields=[
                    WizardField(
                        "Sigma X", "MRP attitude-error component (body-to-reference), X axis.",
                        lambda s: _sc(s).sigma_bn_init[0],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(0, v),
                        -0.9, 0.9, decimals=3, step=0.05, hint='Starting attitude error (MRP)',
                    ),
                    WizardField(
                        "Sigma Y", "MRP attitude-error component (body-to-reference), Y axis.",
                        lambda s: _sc(s).sigma_bn_init[1],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(1, v),
                        -0.9, 0.9, decimals=3, step=0.05, hint='Starting attitude error (MRP)',
                    ),
                    WizardField(
                        "Sigma Z", "MRP attitude-error component (body-to-reference), Z axis.",
                        lambda s: _sc(s).sigma_bn_init[2],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(2, v),
                        -0.9, 0.9, decimals=3, step=0.05, hint='Starting attitude error (MRP)',
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Kept short on purpose: this template needs a fine time step.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.001, 1.0, decimals=4, step=0.01, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "08_mission_sequence_orbit_raise.json": TemplateWizardSpec(
        template_filename="08_mission_sequence_orbit_raise.json",
        pages=[
            WizardPageSpec(
                title="Burn",
                intro='Size of the single prograde burn.',
                fields=[
                    WizardField(
                        "Delta-V (prograde)", "Positive raises the opposite side of the orbit; negative "
                        "(retrograde) lowers it instead.",
                        lambda s: _maneuver_command(s).params["delta_v_m_s"][0],
                        lambda s, v: _maneuver_command(s).params["delta_v_m_s"].__setitem__(0, v),
                        -500.0, 500.0, decimals=2, step=5.0, suffix=" m/s",
                        hint="Positive raises the far side; negative lowers it",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Mission timeline",
                intro="How long each coast segment runs, before and after the burn.",
                fields=[
                    WizardField(
                        "Coast before burn", "How long to propagate before the maneuver command fires.",
                        lambda s: _coast_command(s, "before").params["duration_days"],
                        lambda s, v: _coast_command(s, "before").params.__setitem__("duration_days", v),
                        0.01, 5.0, decimals=3, step=0.05, suffix=" days",
                    ),
                    WizardField(
                        "Coast after burn", "How long to propagate after the maneuver command fires.",
                        lambda s: _coast_command(s, "after").params["duration_days"],
                        lambda s, v: _coast_command(s, "after").params.__setitem__("duration_days", v),
                        0.01, 5.0, decimals=3, step=0.05, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "09_monte_carlo_dispersion_analysis.json": TemplateWizardSpec(
        template_filename="09_monte_carlo_dispersion_analysis.json",
        pages=[
            WizardPageSpec(
                title="Monte Carlo batch",
                intro='Each run draws its own dry mass from this distribution.',
                fields=[
                    WizardField(
                        "Number of runs", "More runs give a smoother distribution of outcomes, at "
                        "proportional runtime cost.",
                        lambda s: float(s.monte_carlo.num_runs),
                        lambda s, v: setattr(s.monte_carlo, "num_runs", int(round(v))),
                        1.0, 1000.0, decimals=0, step=5.0,
                        hint="More runs = smoother statistics, longer runtime",
                    ),
                    WizardField(
                        "Mean mass", "The normal distribution's own mean dry mass.",
                        lambda s: s.monte_carlo.dispersions[0].mean,
                        lambda s, v: setattr(s.monte_carlo.dispersions[0], "mean", v),
                        1.0, 1.0e6, decimals=2, step=10.0, suffix=" kg",
                    ),
                    WizardField(
                        "Std deviation", "A wider spread means more extreme cases appear in the batch.",
                        lambda s: s.monte_carlo.dispersions[0].std_deviation,
                        lambda s, v: setattr(s.monte_carlo.dispersions[0], "std_deviation", v),
                        0.0, 500.0, decimals=2, step=5.0, suffix=" kg",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long each of the batch's cases propagates.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time, per case.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 30.0, decimals=2, step=0.5, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "10_gravity_gradient_torque.json": TemplateWizardSpec(
        template_filename="10_gravity_gradient_torque.json",
        pages=[
            WizardPageSpec(
                title="Inertia spread",
                intro='Equal inertias give zero gravity-gradient torque; more spread, stronger effect.',
                fields=[
                    WizardField(
                        "Ixx", "Body-X principal moment of inertia.",
                        lambda s: _sc(s).inertia_kg_m2[0],
                        lambda s, v: _sc(s).inertia_kg_m2.__setitem__(0, v),
                        0.1, 1.0e5, decimals=2, step=1.0, suffix=" kg*m^2",
                    ),
                    WizardField(
                        "Iyy", "Body-Y principal moment of inertia.",
                        lambda s: _sc(s).inertia_kg_m2[4],
                        lambda s, v: _sc(s).inertia_kg_m2.__setitem__(4, v),
                        0.1, 1.0e5, decimals=2, step=1.0, suffix=" kg*m^2",
                    ),
                    WizardField(
                        "Izz", "Body-Z principal moment of inertia.",
                        lambda s: _sc(s).inertia_kg_m2[8],
                        lambda s, v: _sc(s).inertia_kg_m2.__setitem__(8, v),
                        0.1, 1.0e5, decimals=2, step=1.0, suffix=" kg*m^2",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Orbit altitude",
                intro='Gravity-gradient torque falls off as 1/r³: much stronger in low orbit.',
                fields=[
                    WizardField(
                        "Semi-major axis", "Lower means a stronger gravity-gradient effect.",
                        lambda s: _sc(s).orbit.semi_major_axis_km,
                        lambda s, v: setattr(_sc(s).orbit, "semi_major_axis_km", v),
                        6500.0, 50000.0, decimals=1, step=100.0, suffix=" km",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.1, 10.0, decimals=2, step=0.1, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "11_thruster_attitude_control.json": TemplateWizardSpec(
        template_filename="11_thruster_attitude_control.json",
        pages=[
            WizardPageSpec(
                title="Thruster strength",
                intro='Applied to all 8 thrusters; weaker ones take longer to correct an error.',
                fields=[
                    WizardField(
                        "Max thrust", "Each thruster's own maximum thrust.",
                        _thruster_max_thrust, _set_thruster_max_thrust,
                        0.001, 100.0, decimals=3, step=0.1, suffix=" N",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Initial attitude tip",
                intro='The starting error from the commanded attitude.',
                fields=[
                    WizardField(
                        "Sigma X", "MRP attitude-error component, X axis.",
                        lambda s: _sc(s).sigma_bn_init[0],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(0, v),
                        -0.9, 0.9, decimals=3, step=0.05,
                    ),
                    WizardField(
                        "Sigma Y", "MRP attitude-error component, Y axis.",
                        lambda s: _sc(s).sigma_bn_init[1],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(1, v),
                        -0.9, 0.9, decimals=3, step=0.05,
                    ),
                    WizardField(
                        "Sigma Z", "MRP attitude-error component, Z axis.",
                        lambda s: _sc(s).sigma_bn_init[2],
                        lambda s, v: _sc(s).sigma_bn_init.__setitem__(2, v),
                        -0.9, 0.9, decimals=3, step=0.05,
                    ),
                ],
            ),
        ],
    ),
    "12_reaction_wheel_momentum_dumping.json": TemplateWizardSpec(
        template_filename="12_reaction_wheel_momentum_dumping.json",
        pages=[
            WizardPageSpec(
                title="Desaturation threshold",
                intro='Desaturation burns fire once total wheel momentum crosses this.',
                fields=[
                    WizardField(
                        "Momentum threshold", "A lower threshold triggers desaturation sooner and more often.",
                        lambda s: _sc(s).momentum_dumping.hs_max,
                        lambda s, v: setattr(_sc(s).momentum_dumping, "hs_max", v),
                        1.0, 1000.0, decimals=1, step=5.0, suffix=" N*m*s",
                        hint="Lower = desaturates sooner and more often",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Initial wheel speeds",
                intro='Speeds close to the wheel limit desaturate almost at once.',
                fields=[
                    WizardField("Wheel 1", "rw-1's initial spin rate.", *_wheel_omega_rpm(0),
                                 0.0, 6000.0, decimals=1, step=100.0, suffix=" RPM"),
                    WizardField("Wheel 2", "rw-2's initial spin rate.", *_wheel_omega_rpm(1),
                                 0.0, 6000.0, decimals=1, step=100.0, suffix=" RPM"),
                    WizardField("Wheel 3", "rw-3's initial spin rate.", *_wheel_omega_rpm(2),
                                 0.0, 6000.0, decimals=1, step=100.0, suffix=" RPM"),
                    WizardField("Wheel 4", "rw-4's initial spin rate.", *_wheel_omega_rpm(3),
                                 0.0, 6000.0, decimals=1, step=100.0, suffix=" RPM"),
                ],
            ),
        ],
    ),
    "13_magnetic_torque_rod_momentum_management.json": TemplateWizardSpec(
        template_filename="13_magnetic_torque_rod_momentum_management.json",
        pages=[
            WizardPageSpec(
                title="Wheel speed targets",
                intro='The speed each wheel is steered toward using the torque rods.',
                fields=[
                    WizardField("Wheel 1 target", "rw-1's target speed, saved in rad/s.", *_wheel_bias_rpm(0),
                                 0.0, 5000.0, decimals=1, step=50.0, suffix=" RPM"),
                    WizardField("Wheel 2 target", "rw-2's target speed, saved in rad/s.", *_wheel_bias_rpm(1),
                                 0.0, 5000.0, decimals=1, step=50.0, suffix=" RPM"),
                    WizardField("Wheel 3 target", "rw-3's target speed, saved in rad/s.", *_wheel_bias_rpm(2),
                                 0.0, 5000.0, decimals=1, step=50.0, suffix=" RPM"),
                    WizardField("Wheel 4 target", "rw-4's target speed, saved in rad/s.", *_wheel_bias_rpm(3),
                                 0.0, 5000.0, decimals=1, step=50.0, suffix=" RPM"),
                ],
            ),
            WizardPageSpec(
                title="Control gain and orbit",
                intro='How hard the torque rods react, and the field they work with.',
                fields=[
                    WizardField(
                        "Control gain", "A larger gain reacts faster but can overshoot/oscillate.",
                        lambda s: _sc(s).magnetic_momentum_management.c_gain,
                        lambda s, v: setattr(_sc(s).magnetic_momentum_management, "c_gain", v),
                        0.0001, 1.0, decimals=5, step=0.0005,
                    ),
                    WizardField(
                        "Orbit inclination", "A near-equatorial orbit sees a weaker, less "
                        "favorably-oriented geomagnetic field than a higher-inclination one.",
                        lambda s: _sc(s).orbit.inclination_deg,
                        lambda s, v: setattr(_sc(s).orbit, "inclination_deg", v),
                        0.0, 180.0, decimals=2, step=5.0, suffix=" deg",
                        hint="Higher gives the torque rods a better field to use",
                    ),
                ],
            ),
        ],
    ),
    "14_css_sun_heading_estimation.json": TemplateWizardSpec(
        template_filename="14_css_sun_heading_estimation.json",
        pages=[
            WizardPageSpec(
                title="Sensor field of view",
                intro='Applied to all 8 sun sensors; narrower means fewer lit, a poorer estimate.',
                fields=[
                    WizardField(
                        "Field of view", "Each sensor's full field of view (the whole cone's angle).",
                        _css_fov_deg, _set_css_fov_deg,
                        10.0, 180.0, decimals=1, step=5.0, suffix=" deg",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro="How long to propagate.",
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.001, 10.0, decimals=4, step=0.01, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "15_celestial_body_pointing.json": TemplateWizardSpec(
        template_filename="15_celestial_body_pointing.json",
        pages=[
            WizardPageSpec(
                title="Target pointing axis",
                intro='The body axis kept pointed at the Moon.',
                fields=[
                    WizardField(
                        "pHat X", "Pointing-axis component, body X.",
                        lambda s: _sc(s).fsw_params["pHat_B"][0],
                        lambda s, v: _sc(s).fsw_params["pHat_B"].__setitem__(0, v),
                        -1.0, 1.0, decimals=3, step=0.1,
                    ),
                    WizardField(
                        "pHat Y", "Pointing-axis component, body Y.",
                        lambda s: _sc(s).fsw_params["pHat_B"][1],
                        lambda s, v: _sc(s).fsw_params["pHat_B"].__setitem__(1, v),
                        -1.0, 1.0, decimals=3, step=0.1,
                    ),
                    WizardField(
                        "pHat Z", "Pointing-axis component, body Z.",
                        lambda s: _sc(s).fsw_params["pHat_B"][2],
                        lambda s, v: _sc(s).fsw_params["pHat_B"].__setitem__(2, v),
                        -1.0, 1.0, decimals=3, step=0.1,
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Kept short on purpose: this template needs a fine time step.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time.",
                        lambda s: s.sim_settings.duration_days,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v),
                        0.001, 1.0, decimals=4, step=0.01, suffix=" days",
                    ),
                ],
            ),
        ],
    ),
    "16_lambert_transfer.json": TemplateWizardSpec(
        template_filename="16_lambert_transfer.json",
        pages=[
            WizardPageSpec(
                title="Transfer target",
                intro='Where and when the transfer arrives; the coast after it follows automatically.',
                fields=[
                    WizardField(
                        "Coast to burn point", "How long to coast before the burn; saved in days.",
                        lambda s: _coast_command(s, "burn point").params["duration_days"] * 86400.0,
                        lambda s, v: _coast_command(s, "burn point").params.__setitem__("duration_days",
                                                                                         v / 86400.0),
                        10.0, 100000.0, decimals=1, step=10.0, suffix=" s",
                        hint="Where on the orbit the burn happens",
                    ),
                    WizardField(
                        "Target range", "Distance from the central body's center (along the same "
                        "-X direction this template already targets).",
                        _lambert_target_range_m, _set_lambert_target_range_m,
                        1.0e5, 1.0e8, decimals=0, step=1000.0, suffix=" m",
                        hint="Distance from the central body's centre",
                    ),
                    WizardField(
                        "Time of flight", "Very short times need very large (often rejected) delta-Vs.",
                        _lambert_tof_s, _set_lambert_tof_s,
                        10.0, 100000.0, decimals=1, step=10.0, suffix=" s",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Transfer constraints",
                intro='Checks a solved transfer must pass.',
                fields=[
                    WizardField(
                        "Max distance from target", "Reject a solution whose arrival misses the target "
                        "position by more than this.",
                        lambda s: _lambert_command(s).params["max_distance_target_m"],
                        lambda s, v: _lambert_command(s).params.__setitem__("max_distance_target_m", v),
                        1.0, 1.0e6, decimals=1, step=10.0, suffix=" m",
                        hint="Reject a solution that misses the target by more",
                    ),
                    WizardField(
                        "Min orbit radius", "Reject any transfer trajectory that would dip below this "
                        "radius (e.g. through the central body's own surface).",
                        lambda s: _lambert_command(s).params["min_orbit_radius_m"],
                        lambda s, v: _lambert_command(s).params.__setitem__("min_orbit_radius_m", v),
                        1.0e5, 1.0e8, decimals=0, step=1000.0, suffix=" m",
                        hint="Reject transfers that dip below this radius",
                    ),
                ],
            ),
        ],
    ),
    "17_fuel_tank_depletion.json": TemplateWizardSpec(
        template_filename="17_fuel_tank_depletion.json",
        pages=[
            WizardPageSpec(
                title="Fuel tank",
                intro='Start below about 0.185 kg of propellant to see the tank run dry mid-burn.',
                fields=[
                    WizardField(
                        "Initial propellant", "How much propellant the tank starts with.",
                        lambda s: _sc(s).fuel_tank.propellant_mass_kg,
                        lambda s, v: setattr(_sc(s).fuel_tank, "propellant_mass_kg", v),
                        0.001, 100.0, decimals=3, step=0.05, suffix=" kg",
                    ),
                    WizardField(
                        "Tank capacity", "The tank's own maximum propellant mass.",
                        lambda s: _sc(s).fuel_tank.max_propellant_mass_kg,
                        lambda s, v: setattr(_sc(s).fuel_tank, "max_propellant_mass_kg", v),
                        0.001, 100.0, decimals=3, step=0.05, suffix=" kg",
                    ),
                ],
            ),
        ],
    ),
    "19_sun_pointing_comms_link.json": TemplateWizardSpec(
        template_filename="19_sun_pointing_comms_link.json",
        pages=[
            WizardPageSpec(
                title="Ground-station pass geometry",
                intro='How easily the spacecraft gets and keeps a link with berlin-gs.',
                fields=[
                    WizardField(
                        "Minimum elevation", "The lowest elevation angle (above the local horizon) "
                        "counted as real access – lower means longer, more frequent, but lower "
                        "-quality passes.",
                        lambda s: s.ground_stations[0].min_elevation_deg,
                        lambda s, v: setattr(s.ground_stations[0], "min_elevation_deg", v),
                        0.0, 89.0, decimals=1, step=5.0, suffix=" deg",
                        hint="Lowest elevation counted as a pass",
                    ),
                ],
            ),
            WizardPageSpec(
                title="RF link / antenna pointing",
                intro='How much pointing error during mode switches costs in link margin.',
                fields=[
                    WizardField(
                        "Antenna beamwidth", "The downlink antenna's half-power beamwidth – "
                        "narrower means a pointing error costs MORE link margin.",
                        lambda s: _sc(s).rf_link.antenna_beamwidth_deg,
                        lambda s, v: setattr(_sc(s).rf_link, "antenna_beamwidth_deg", v),
                        1.0, 180.0, decimals=1, step=5.0, suffix=" deg",
                        hint="Narrower = pointing errors cost more margin",
                    ),
                    WizardField(
                        "Comms transmitter power", "Extra electrical power the downlink "
                        "transmitter draws from the battery, only while actually "
                        "ground-station-pointing.",
                        lambda s: _sc(s).comms_pointing.comms_power_w,
                        lambda s, v: setattr(_sc(s).comms_pointing, "comms_power_w", v),
                        0.0, 200.0, decimals=1, step=5.0, suffix=" W",
                        hint="Extra draw while pointing at the station",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Simulation length",
                intro='Longer runs show more passes but record more data.',
                fields=[
                    WizardField(
                        "Duration", "Total simulated time. Berlin's next passes come about 13 h after the first two.",
                        lambda s: s.sim_settings.duration_days * 24.0,
                        lambda s, v: setattr(s.sim_settings, "duration_days", v / 24.0),
                        0.5, 336.0, decimals=2, step=0.25, suffix=" h",
                        hint="Next Berlin passes come about 13 h later",
                    ),
                ],
            ),
        ],
    ),
    "20_thermal_simulation.json": TemplateWizardSpec(
        template_filename="20_thermal_simulation.json",
        pages=[
            WizardPageSpec(
                title="Thermal sensor",
                intro="therm-1: an outside component's temperature through sunlight and eclipse.",
                fields=[
                    WizardField(
                        "Surface area", "Larger means more solar absorption AND more radiative "
                        "emission – both scale together.",
                        lambda s: _thermal_sensor(s).params["area_m2"],
                        lambda s, v: _thermal_sensor(s).params.__setitem__("area_m2", v),
                        0.001, 10.0, decimals=3, step=0.01, suffix=" m^2",
                        hint="More solar heating and more radiative cooling",
                    ),
                    WizardField(
                        "Mass", "Combined with specific heat below, this is the sensor's thermal "
                        "mass – larger means a slower, smoother response to each sunlight/eclipse "
                        "transition.",
                        lambda s: _thermal_sensor(s).params["mass_kg"],
                        lambda s, v: _thermal_sensor(s).params.__setitem__("mass_kg", v),
                        0.01, 50.0, decimals=2, step=0.1, suffix=" kg",
                        hint="With specific heat, the thermal mass: larger = slower",
                    ),
                    WizardField(
                        "Internal power draw", "Electrical power dissipated as heat inside the "
                        "sensor itself – adds a constant heating term on top of the solar one.",
                        lambda s: _thermal_sensor(s).params["power_draw_w"],
                        lambda s, v: _thermal_sensor(s).params.__setitem__("power_draw_w", v),
                        0.0, 50.0, decimals=2, step=0.5, suffix=" W", hint='Heat generated inside the sensor',
                    ),
                ],
            ),
            WizardPageSpec(
                title="Reaction wheel motor thermal",
                intro="rw-1's motor heating from spin losses, separate from the sensor.",
                fields=[
                    WizardField(
                        "Motor efficiency", "Closer to 1.0 means less waste heat and a flatter "
                        "temperature curve – 1.0 itself is rejected (modeled as a real "
                        "inefficiency).",
                        lambda s: _rw_with_motor_thermal(s).params["motor_thermal_efficiency"],
                        lambda s, v: _rw_with_motor_thermal(s).params.__setitem__(
                            "motor_thermal_efficiency", v),
                        0.01, 0.99, decimals=2, step=0.05,
                        hint="Closer to 1 = less waste heat (1.0 not allowed)",
                    ),
                    WizardField(
                        "Ambient thermal resistance", "Lower means heat dissipates to the "
                        "surroundings faster – the motor temperature settles closer to ambient.",
                        lambda s: _rw_with_motor_thermal(s).params["motor_thermal_ambient_resistance_w_c"],
                        lambda s, v: _rw_with_motor_thermal(s).params.__setitem__(
                            "motor_thermal_ambient_resistance_w_c", v),
                        0.1, 100.0, decimals=2, step=0.5, suffix=" C/W",
                        hint="Lower = settles closer to ambient",
                    ),
                ],
            ),
        ],
    ),
    "21_disturbance_torques.json": TemplateWizardSpec(
        template_filename="21_disturbance_torques.json",
        pages=[
            WizardPageSpec(
                title="Solar array",
                intro="Applied to both spacecraft, so they stay identical apart from the rods.",
                fields=[
                    WizardField(
                        "Array offset (body y)", "How far the array's centre of pressure sits to one side "
                        "of the centre of mass. 0 removes the solar-pressure torque.",
                        lambda s: _array_facets(s)[0].location_b[1], _set_array_offset_y,
                        -10.0, 10.0, decimals=2, step=0.25, suffix=" m",
                        hint="0 = no torque from the array",
                    ),
                    WizardField(
                        "Array area", "Area of the array's front (and back) facet.",
                        lambda s: _array_facets(s)[0].area_m2, _set_array_area,
                        0.1, 50.0, decimals=2, step=0.5, suffix=" m^2",
                        hint="Torque grows with area",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Torque rods",
                intro="rods-on's three torque rods.",
                fields=[
                    WizardField(
                        "Rod strength", "Each rod's largest magnetic dipole.",
                        _rod_dipole, _set_rod_dipole,
                        0.5, 500.0, decimals=1, step=5.0, suffix=" A*m^2",
                        hint="Weaker rods let more momentum build up",
                    ),
                ],
            ),
        ],
    ),
    "22_starter_first_leo_satellite.json": TemplateWizardSpec(
        template_filename="22_starter_first_leo_satellite.json",
        pages=[
            _sun_synchronous_orbit_page("Lower orbits feel more drag and decay faster."),
            WizardPageSpec(
                title="Spacecraft",
                intro="Mass and size set how strongly drag slows the satellite.",
                fields=[
                    WizardField(
                        "Dry mass", "The spacecraft's mass without propellant.",
                        lambda s: _sc(s).dry_mass_kg, lambda s, v: setattr(_sc(s), "dry_mass_kg", v),
                        1.0, 5000.0, decimals=1, step=10.0, suffix=" kg", hint="Heavier = less slowed by drag",
                    ),
                    WizardField(
                        "Drag area", "Cross-sectional area facing the flow.",
                        lambda s: _sc(s).drag_area_m2, lambda s, v: setattr(_sc(s), "drag_area_m2", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" m^2", hint="Bigger = more drag",
                    ),
                ],
            ),
            _duration_page("Longer runs show more decay and more passes.", SimSettings._MAX_DURATION_DAYS),
        ],
    ),
    "23_starter_complete_small_satellite.json": TemplateWizardSpec(
        template_filename="23_starter_complete_small_satellite.json",
        pages=[
            WizardPageSpec(
                title="Downlink",
                intro="The radio link to berlin-gs during the pass.",
                fields=[
                    WizardField(
                        "Transmitter power", "RF output power of the downlink transmitter.",
                        lambda s: _sc(s).rf_link.tx_power_w, lambda s, v: setattr(_sc(s).rf_link, "tx_power_w", v),
                        0.1, 100.0, decimals=1, step=1.0, suffix=" W", hint="More power = more link margin",
                    ),
                    WizardField(
                        "Data rate", "Downlink data rate.",
                        lambda s: _sc(s).rf_link.data_rate_bps / 1.0e6,
                        lambda s, v: setattr(_sc(s).rf_link, "data_rate_bps", v * 1.0e6),
                        0.01, 1000.0, decimals=2, step=1.0, suffix=" Mbit/s", hint="Faster = less link margin",
                    ),
                    WizardField(
                        "Minimum elevation", "The lowest elevation above the horizon counted as a pass.",
                        lambda s: s.ground_stations[0].min_elevation_deg,
                        lambda s, v: setattr(s.ground_stations[0], "min_elevation_deg", v),
                        0.0, 89.0, decimals=1, step=5.0, suffix=" deg", hint="Lowest elevation counted as a pass",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Mission timeline",
                intro="The sequence stops at the pass; this is the coast after it.",
                fields=[
                    WizardField(
                        "Coast after the pass", "How long the last propagate runs after the pass ends.",
                        lambda s: _final_coast_command(s).params["duration_days"],
                        lambda s, v: _final_coast_command(s).params.__setitem__("duration_days", v),
                        0.001, 1.0, decimals=3, step=0.01, suffix=" days", hint="0.04 days is about an hour",
                    ),
                ],
            ),
        ],
    ),
    "24_formation_mean_element_control.json": TemplateWizardSpec(
        template_filename="24_formation_mean_element_control.json",
        pages=[
            WizardPageSpec(
                title="Formation control",
                intro="Basilisk's mean-element feedback holds follower-1 ahead of chief-1.",
                fields=[
                    WizardField(
                        "Target separation", "The along-track distance follower-1 holds ahead of chief-1.",
                        lambda s: _follower(s).phasing_keeping.target_separation_km[0],
                        lambda s, v: _follower(s).phasing_keeping.target_separation_km.__setitem__(0, v),
                        1.0, 1000.0, decimals=2, step=5.0, suffix=" km",
                        hint="Distance the follower holds ahead of the chief",
                    ),
                    WizardField(
                        "Mean-element gain", "Feedback gain per kilogram of spacecraft: higher holds "
                        "tighter and spends more delta-V.",
                        lambda s: _follower(s).phasing_keeping.mean_oe_gain,
                        lambda s, v: setattr(_follower(s).phasing_keeping, "mean_oe_gain", v),
                        1.0, 1.0e6, decimals=0, step=500.0, suffix=" m^2/s^3",
                        hint="Higher = tighter hold, more delta-V",
                    ),
                ],
            ),
            _duration_page("The law acts continuously, so a few days already show it.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "25_monte_carlo_orbit_and_drag_dispersions.json": TemplateWizardSpec(
        template_filename="25_monte_carlo_orbit_and_drag_dispersions.json",
        pages=[
            WizardPageSpec(
                title="Monte Carlo batch",
                intro="Each run draws its own starting orbit and drag coefficient.",
                fields=[
                    WizardField(
                        "Number of runs", "More runs give smoother statistics, at proportional runtime.",
                        lambda s: float(s.monte_carlo.num_runs),
                        lambda s, v: setattr(s.monte_carlo, "num_runs", int(round(v))),
                        1.0, 1000.0, decimals=0, step=5.0,
                        hint="More runs = smoother statistics, longer runtime",
                    ),
                    WizardField(
                        "Semi-major axis spread", "1-sigma spread of the starting semi-major axis.",
                        *_orbit_element_spread("semi_major_axis_km"),
                        0.0, 100.0, decimals=2, step=0.5, suffix=" km", hint="1-sigma, around the nominal orbit",
                    ),
                    WizardField(
                        "Inclination spread", "1-sigma spread of the starting inclination.",
                        *_orbit_element_spread("inclination_deg"),
                        0.0, 5.0, decimals=3, step=0.01, suffix=" deg", hint="1-sigma, around the nominal orbit",
                    ),
                    WizardField(
                        "Along-track spread", "1-sigma spread of the starting true anomaly.",
                        *_orbit_element_spread("true_anomaly_deg"),
                        0.0, 10.0, decimals=3, step=0.05, suffix=" deg", hint="1-sigma position along the orbit",
                    ),
                    WizardField(
                        "Drag coefficient, low", "The lowest drag coefficient a run can draw.",
                        *_drag_coeff_bound(0), 1.0, 4.0, decimals=2, step=0.1,
                        hint="Each run draws Cd between low and high",
                    ),
                    WizardField(
                        "Drag coefficient, high", "The highest drag coefficient a run can draw.",
                        *_drag_coeff_bound(1), 1.0, 4.0, decimals=2, step=0.1,
                        hint="Must stay above the low end",
                    ),
                ],
            ),
            _duration_page("Each run's length: the spread grows with time.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "26_earth_observation_data_downlink.json": TemplateWizardSpec(
        template_filename="26_earth_observation_data_downlink.json",
        pages=[
            WizardPageSpec(
                title="Data and downlink",
                intro="The camera fills the memory; Berlin's passes empty it while the patch's link closes.",
                fields=[
                    WizardField(
                        "Memory capacity", "Onboard memory for the camera and housekeeping data.",
                        lambda s: _sc(s).data_handling.storage_capacity_gbit,
                        lambda s, v: setattr(_sc(s).data_handling, "storage_capacity_gbit", v),
                        0.1, 1000.0, decimals=2, step=1.0, suffix=" Gbit", hint="8 Gbit lost nothing in 2 days",
                    ),
                    WizardField(
                        "Camera data rate", "The camera's orbit-average data rate.",
                        lambda s: _sc(s).data_handling.instruments[0].data_rate_bps / 1.0e3,
                        lambda s, v: setattr(_sc(s).data_handling.instruments[0], "data_rate_bps", v * 1.0e3),
                        0.1, 1.0e5, decimals=1, step=10.0, suffix=" kbit/s", hint="More data = fuller memory",
                    ),
                    WizardField(
                        "Downlink data rate", "What the transmitter sends while the link closes.",
                        lambda s: _sc(s).rf_link.data_rate_bps / 1.0e6,
                        lambda s, v: setattr(_sc(s).rf_link, "data_rate_bps", v * 1.0e6),
                        0.01, 1000.0, decimals=2, step=1.0, suffix=" Mbit/s", hint="Faster = less link margin",
                    ),
                    WizardField(
                        "Transmitter power", "RF output power of the downlink transmitter.",
                        lambda s: _sc(s).rf_link.tx_power_w, lambda s, v: setattr(_sc(s).rf_link, "tx_power_w", v),
                        0.1, 100.0, decimals=1, step=0.5, suffix=" W", hint="More power = more link margin",
                    ),
                ],
            ),
            _duration_page("Berlin's pass groups come twice a day, so two days show the memory filling twice.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "55_earth_observation_payloads.json": TemplateWizardSpec(
        template_filename="55_earth_observation_payloads.json",
        pages=[
            WizardPageSpec(
                title="Camera",
                intro="The payload is beside the run: its numbers are on Scenario › Payloads.",
                fields=[
                    WizardField(
                        "Aperture", "The diameter of the camera's telescope.",
                        lambda s: s.payloads.items[0].optical.aperture_mm,
                        lambda s, v: setattr(s.payloads.items[0].optical, "aperture_mm", v),
                        10.0, 2000.0, decimals=0, step=50.0, suffix=" mm", hint="Larger: more light and a sharper image",
                    ),
                    WizardField(
                        "Focal length", "The camera's focal length.",
                        lambda s: s.payloads.items[0].optical.focal_length_mm,
                        lambda s, v: setattr(s.payloads.items[0].optical, "focal_length_mm", v),
                        100.0, 20000.0, decimals=0, step=100.0, suffix=" mm", hint="Longer: smaller pixels, a narrower strip",
                    ),
                    WizardField(
                        "Duty cycle", "The part of each orbit in which the camera takes images.",
                        lambda s: s.payloads.items[0].duty_cycle * 100.0,
                        lambda s, v: setattr(s.payloads.items[0], "duty_cycle", v / 100.0),
                        0.1, 100.0, decimals=1, step=1.0, suffix=" %", hint="More: more area and more data",
                    ),
                ],
            ),
            _duration_page("Two orbits show the camera on the day side and on the night side.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "27_flexible_solar_arrays.json": TemplateWizardSpec(
        template_filename="27_flexible_solar_arrays.json",
        pages=[
            WizardPageSpec(
                title="Flexible wings",
                intro="Both wings get the same values. The turn to the Sun at the start swings them.",
                fields=[
                    WizardField(
                        "First mode", "Each wing's first bending frequency with the hub held fixed.",
                        lambda s: _sc(s).solar_arrays[0].first_mode_hz,
                        lambda s, v: _set_all_arrays(s, "first_mode_hz", v),
                        0.01, 100.0, decimals=3, step=0.05, suffix=" Hz", hint="0.05 Hz swings 0.94°",
                    ),
                    WizardField(
                        "Damping ratio", "Each wing's structural damping, as a fraction of critical.",
                        lambda s: _sc(s).solar_arrays[0].damping_ratio * 100.0,
                        lambda s, v: _set_all_arrays(s, "damping_ratio", v / 100.0),
                        0.0, 99.0, decimals=2, step=0.5, suffix=" %", hint="The attitude control damps most",
                    ),
                ],
            ),
            _duration_page("The wings ring out within minutes; longer runs add orbits of power.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "28_octagonal_bus_3d_model.json": TemplateWizardSpec(
        template_filename="28_octagonal_bus_3d_model.json",
        pages=[
            WizardPageSpec(
                title="3D model",
                intro="The mass, center of mass and inertia follow from the parts. The editor has the rest.",
                fields=[
                    WizardField(
                        "Payload electronics position x", "Where this heavy unit sits in the bus, along x from B.",
                        lambda s: _model_part(s, "payload electronics").position_b_m[0],
                        lambda s, v: _set_model_part(s, "payload electronics", lambda part: _set_part_x(part, v)),
                        -0.35, 0.35, decimals=3, step=0.05, suffix=" m", hint="0 m: rw-y stays near 2 RPM",
                    ),
                    WizardField(
                        "Bus mass", "The bus's outer panels, without the other parts.",
                        lambda s: _model_part(s, "bus").mass_kg,
                        lambda s, v: _set_model_part(s, "bus", lambda part: setattr(part, "mass_kg", v)),
                        10.0, 2000.0, decimals=1, step=10.0, suffix=" kg", hint="Heavier = smaller offset",
                    ),
                ],
            ),
            _duration_page("Each orbit adds about 2 RPM to rw-y; longer runs show the drift grow.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "32_smallsat_design_checks.json": TemplateWizardSpec(
        template_filename="32_smallsat_design_checks.json",
        pages=[
            WizardPageSpec(
                title="Design",
                intro="Model › Design checks shows what these change; a run records torques and shading.",
                fields=[
                    WizardField(
                        "Star tracker tilt", "How far below the arrays' plane st-1 looks.",
                        _tracker_tilt_deg, _set_tracker_tilt_deg,
                        -30.0, 30.0, decimals=1, step=1.0, suffix=" deg", hint="0°: the array leaves its view",
                    ),
                    WizardField(
                        "Plume half-angle", "The station-keeping nozzle's plume cone, half its full angle.",
                        lambda s: _equipment(s, "sk thruster").mount.plume_half_angle_deg,
                        lambda s, v: setattr(_equipment(s, "sk thruster").mount, "plume_half_angle_deg", v),
                        1.0, 89.0, decimals=1, step=1.0, suffix=" deg", hint="10°: the plume clears the array",
                    ),
                ],
            ),
            _duration_page("One orbit records the torques and the shading; longer runs add orbits.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "33_microsat_thermal.json": TemplateWizardSpec(
        template_filename="33_microsat_thermal.json",
        pages=[
            WizardPageSpec(
                title="Thermal",
                intro="Thermal › Solve solves the cases on the run and shows what these change.",
                fields=[
                    WizardField(
                        "Safe-mode avionics power", "What the avionics dissipate in the cold safe-mode case.",
                        _safe_mode_power_w, _set_safe_mode_power_w,
                        0.0, 60.0, decimals=1, step=1.0, suffix=" W", hint="20 W: the avionics stay in range",
                    ),
                    WizardField(
                        "Battery heater A", "The power of the battery's main thermostatic heater.",
                        lambda s: _heater(s, "battery heater A").power_w,
                        lambda s, v: setattr(_heater(s, "battery heater A"), "power_w", v),
                        0.0, 50.0, decimals=1, step=1.0, suffix=" W", hint="Thermal › Solve sizes it",
                    ),
                ],
            ),
            _duration_page("The thermal cases are orbit-periodic: a longer run adds orbits, not accuracy.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "34_microsat_flexible_thermal.json": TemplateWizardSpec(
        template_filename="34_microsat_flexible_thermal.json",
        pages=[
            WizardPageSpec(
                title="Thermal studies",
                intro="Thermal › Solve solves the cases; Thermal › Studies runs the Monte Carlo set here.",
                fields=[
                    WizardField(
                        "Battery isolators", "The conductance from the bus to the battery, through its isolators.",
                        lambda s: _conductor(s, "battery isolators").conductance_w_k,
                        lambda s, v: setattr(_conductor(s, "battery isolators"), "conductance_w_k", v),
                        0.01, 10.0, decimals=2, step=0.1, suffix=" W/K", hint="Higher keeps the battery cooler",
                    ),
                    WizardField(
                        "Monte Carlo runs", "How many runs the thermal Monte Carlo draws.",
                        lambda s: float(s.spacecraft[0].thermal.monte_carlo.runs),
                        lambda s, v: setattr(s.spacecraft[0].thermal.monte_carlo, "runs", int(v)),
                        2.0, 500.0, decimals=0, step=10.0, suffix=" runs", hint="Each run takes about a second",
                    ),
                ],
            ),
            _duration_page("The thermal cases are orbit-periodic: a longer run adds orbits, not accuracy.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "35_eo_operations_week.json": TemplateWizardSpec(
        template_filename="35_eo_operations_week.json",
        pages=[
            WizardPageSpec(
                title="Operations",
                intro="Run › Plan plans the week with these limits.",
                fields=[
                    WizardField(
                        "Daily contact time", "How long the ground segment books contacts each day.",
                        lambda s: _planned(s).max_contact_s_per_day / 60.0,
                        _set_daily_contact,
                        5.0, 600.0, decimals=0, step=5.0, suffix=" min", hint="More empties the memory",
                    ),
                    WizardField(
                        "Off-nadir limit", "The largest off-nadir angle at which a target may be imaged.",
                        lambda s: s.operations.targets[0].max_off_nadir_deg,
                        _set_off_nadir,
                        5.0, 60.0, decimals=0, step=5.0, suffix=" deg", hint="Larger opens more windows",
                    ),
                ],
            ),
        ],
    ),
    "37_monte_carlo_requirements_and_sensitivity.json": TemplateWizardSpec(
        template_filename="37_monte_carlo_requirements_and_sensitivity.json",
        pages=[
            WizardPageSpec(
                title="Monte Carlo batch",
                intro="Each run draws its own orbit, drag coefficient and dry mass.",
                fields=[
                    WizardField(
                        "Number of runs", "More runs give a tighter bound and smoother statistics, at "
                        "proportional runtime.",
                        lambda s: float(s.monte_carlo.num_runs),
                        lambda s, v: setattr(s.monte_carlo, "num_runs", int(round(v))),
                        1.0, 1000.0, decimals=0, step=5.0, hint="More runs = tighter bound, longer runtime",
                    ),
                    WizardField(
                        "Batch seed", "The draws come from this number: another seed, other draws.",
                        lambda s: float(s.monte_carlo.seed),
                        lambda s, v: setattr(s.monte_carlo, "seed", int(round(v))),
                        0.0, 2147483647.0, decimals=0, step=1.0, kind="int", hint="Same seed, same draws",
                    ),
                    WizardField(
                        "Drag coefficient, low", "The lowest drag coefficient a run can draw.",
                        *_drag_coeff_bound(0), 1.0, 4.0, decimals=2, step=0.1,
                        hint="Each run draws Cd between low and high",
                    ),
                    WizardField(
                        "Drag coefficient, high", "The highest drag coefficient a run can draw.",
                        *_drag_coeff_bound(1), 1.0, 4.0, decimals=2, step=0.1,
                        hint="Must stay above the low end",
                    ),
                    WizardField(
                        "Dry mass spread", "1-sigma spread of the dry mass around the spacecraft's 150 kg.",
                        *_dry_mass_spread(), 0.0, 50.0, decimals=1, step=0.5, suffix=" kg", hint="1-sigma",
                    ),
                ],
            ),
            WizardPageSpec(
                title="Requirements",
                intro="Each requirement is judged on the runs, with its bound at 90 % confidence.",
                fields=[
                    WizardField(
                        "Lowest altitude", "R-ALT-01: every run's lowest altitude must be at least this.",
                        *_requirement_limit("R-ALT-01"), 0.0, 2000.0, decimals=1, step=1.0, suffix=" km",
                        hint="R-ALT-01, allowed probability 0.1",
                    ),
                    WizardField(
                        "Semi-major axis change", "R-DECAY-01: every run's mean semi-major axis change must be "
                        "at least this (a decay is negative).",
                        *_requirement_limit("R-DECAY-01"), -100.0, 0.0, decimals=3, step=0.001, suffix=" km",
                        hint="R-DECAY-01, no allowed probability",
                    ),
                ],
            ),
            _duration_page("Each run's length: the decay and the spread grow with time.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "36_constellation_operations.json": TemplateWizardSpec(
        template_filename="36_constellation_operations.json",
        pages=[
            WizardPageSpec(
                title="Operations",
                intro="Run › Plan shares the two stations among the three spacecraft.",
                fields=[
                    WizardField(
                        "Station capacity", "How many spacecraft each station serves at once.",
                        lambda s: float(s.operations.stations[0].capacity),
                        _set_capacity,
                        1.0, 3.0, decimals=0, step=1.0, suffix=" spacecraft", hint="More removes contention",
                    ),
                    WizardField(
                        "Daily contact time", "How long each spacecraft may be in contact each day.",
                        lambda s: _planned(s).max_contact_s_per_day / 60.0,
                        _set_daily_contact,
                        5.0, 600.0, decimals=0, step=5.0, suffix=" min", hint="Per spacecraft",
                    ),
                ],
            ),
        ],
    ),
    "29_roe_formation_helix.json": TemplateWizardSpec(
        template_filename="29_roe_formation_helix.json",
        pages=[
            WizardPageSpec(
                title="Helix",
                intro="follower-1 moves from 2 km behind chief-1 to a helix around it.",
                fields=[
                    WizardField(
                        "Start of the helix", "The day follower-1 starts the move to the helix.",
                        lambda s: _roe_helix(s).start_day,
                        lambda s, v: setattr(_roe_helix(s), "start_day", v),
                        0.01, 90.0, decimals=2, step=0.5, suffix=" day", hint="Before it: 2 km behind",
                    ),
                    WizardField(
                        "Radial size", "Half the helix's radial size: a times the eccentricity vector.",
                        lambda s: _roe_helix(s).roe_m[3],
                        lambda s, v: _set_roe_helix(s, 3, v),
                        0.0, 5000.0, decimals=1, step=50.0, suffix=" m", hint="0 m: not passively safe",
                    ),
                    WizardField(
                        "Cross-track size", "Half the helix's cross-track size: a times the inclination "
                        "vector.",
                        lambda s: _roe_helix(s).roe_m[5],
                        lambda s, v: _set_roe_helix(s, 5, v),
                        0.0, 5000.0, decimals=1, step=50.0, suffix=" m", hint="0 m: not passively safe",
                    ),
                ],
            ),
            _duration_page("The move takes about 1.5 days; the rest holds the helix.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "30_mars_optical_navigation.json": TemplateWizardSpec(
        template_filename="30_mars_optical_navigation.json",
        pages=[
            WizardPageSpec(
                title="Camera",
                intro="probe-1 navigates from the size and place of Mars's disk in its images.",
                fields=[
                    WizardField(
                        "Disk radius noise", "1-sigma noise on the disk's radius, which sets the range error.",
                        lambda s: _camera(s).radius_noise_px,
                        lambda s, v: setattr(_camera(s), "radius_noise_px", v),
                        0.0, 10.0, decimals=2, step=0.1, suffix=" px", hint="0 px: exact range",
                    ),
                    WizardField(
                        "Largest phase angle", "Images from beyond this Sun-Mars-camera angle are not used.",
                        lambda s: _camera(s).max_phase_angle_deg,
                        lambda s, v: setattr(_camera(s), "max_phase_angle_deg", v),
                        1.0, 180.0, decimals=1, step=5.0, suffix=" deg", hint="180°: the night side too",
                    ),
                    WizardField(
                        "Initial position uncertainty", "How far off the filter starts (1 sigma, each axis).",
                        lambda s: _camera(s).initial_position_sigma_m / 1000.0,
                        lambda s, v: setattr(_camera(s), "initial_position_sigma_m", v * 1000.0),
                        0.001, 10000.0, decimals=3, step=10.0, suffix=" km", hint="The filter's start",
                    ),
                ],
            ),
            _duration_page("One orbit is 20 hours; the filter settles within the first day.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "31_eros_landmark_navigation.json": TemplateWizardSpec(
        template_filename="31_eros_landmark_navigation.json",
        pages=[
            WizardPageSpec(
                title="Landmark camera",
                intro="probe-1 navigates from the pixels of landmarks on Eros's surface.",
                fields=[
                    WizardField(
                        "Landmarks", "How many landmarks are placed on the shape model.",
                        lambda s: _landmark_camera(s).landmark_count,
                        lambda s, v: setattr(_landmark_camera(s), "landmark_count", int(v)),
                        1, 1000, decimals=0, step=10, kind="int", hint="Spread evenly by area",
                    ),
                    WizardField(
                        "Added pixel noise", "1-sigma noise on each landmark's pixel, on top of the rounding.",
                        lambda s: _landmark_camera(s).pixel_noise_px,
                        lambda s, v: setattr(_landmark_camera(s), "pixel_noise_px", v),
                        0.0, 10.0, decimals=2, step=0.1, suffix=" px", hint="0 px: whole pixels only",
                    ),
                    WizardField(
                        "Initial position uncertainty", "How far off the filter starts (1 sigma, each axis).",
                        lambda s: _landmark_camera(s).initial_position_sigma_m,
                        lambda s, v: setattr(_landmark_camera(s), "initial_position_sigma_m", v),
                        0.001, 100000.0, decimals=3, step=10.0, suffix=" m", hint="The filter's start",
                    ),
                ],
            ),
            _duration_page("One orbit takes 17 hours; about 2 minutes of computing per simulated day.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "38_budgets_equipment_power_mass_propellant.json": TemplateWizardSpec(
        template_filename="38_budgets_equipment_power_mass_propellant.json",
        pages=[
            WizardPageSpec(
                title="Budgets",
                intro="The Budgets area shows what these change; each number keeps its source.",
                fields=[
                    WizardField(
                        "System power margin", "The margin on the sum of the margined loads of each mode.",
                        lambda s: _sc(s).budgets.system_power_margin_percent.value,
                        lambda s, v: setattr(_sc(s).budgets.system_power_margin_percent, "value", v),
                        0.0, 100.0, decimals=1, step=1.0, suffix=" %", hint="On the sum of the margined loads",
                    ),
                    WizardField(
                        "Distribution loss", "The share of the power lost between the source and the loads.",
                        lambda s: _sc(s).budgets.distribution_loss.value,
                        lambda s, v: setattr(_sc(s).budgets.distribution_loss, "value", v),
                        0.0, 0.5, decimals=3, step=0.01, hint="0 to below 1",
                    ),
                    WizardField(
                        "Mass limit", "The launch mass the mass budget compares its total with.",
                        lambda s: _sc(s).model.mass_budget.mass_limit_kg,
                        lambda s, v: setattr(_sc(s).model.mass_budget, "mass_limit_kg", v),
                        1.0, 1000.0, decimals=1, step=5.0, suffix=" kg",
                        hint="Spacecraft model › Mass budget shows the headroom",
                    ),
                    WizardField(
                        "Tank capacity", "The most propellant the tank holds: the propellant budget compares "
                        "its total with it.",
                        lambda s: _sc(s).propellant_budget.tank_capacity_kg,
                        lambda s, v: setattr(_sc(s).propellant_budget, "tank_capacity_kg", v),
                        0.0, 100.0, decimals=1, step=1.0, suffix=" kg", hint="Orbit › Delta-V and propellant compares",
                    ),
                ],
            ),
            _duration_page("The budgets need no run; a day of orbit takes seconds.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "39_orbit_inputs_tle_and_state_vector.json": TemplateWizardSpec(
        template_filename="39_orbit_inputs_tle_and_state_vector.json",
        pages=[
            WizardPageSpec(
                title="State vector",
                intro="state-sat's position and velocity are made again for these altitudes, at its perigee.",
                fields=[
                    WizardField(
                        "Perigee altitude", "state-sat's lowest altitude above the equatorial radius.",
                        *_state_apsis(0), 200.0, 5000.0, decimals=3, step=10.0, suffix=" km",
                        hint="Lowest point of state-sat's orbit",
                    ),
                    WizardField(
                        "Apogee altitude", "state-sat's highest altitude above the equatorial radius.",
                        *_state_apsis(1), 200.0, 40000.0, decimals=3, step=10.0, suffix=" km",
                        hint="Highest point of state-sat's orbit",
                    ),
                ],
            ),
            _duration_page("The three orbits are compared over this time.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "40_continuous_low_thrust.json": TemplateWizardSpec(
        template_filename="40_continuous_low_thrust.json",
        pages=[
            WizardPageSpec(
                title="Thruster",
                intro="ep-sat's electric thruster fires along the velocity for the whole run.",
                fields=[
                    WizardField(
                        "Thrust", "The thruster's constant force.",
                        lambda s: _spacecraft("ep-sat")(s).constant_thrust.thrust_n * 1e3,
                        lambda s, v: setattr(_spacecraft("ep-sat")(s).constant_thrust, "thrust_n", v / 1e3),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" mN", hint="More thrust = faster rise",
                    ),
                    WizardField(
                        "Specific impulse", "Thrust per propellant flow, in seconds.",
                        lambda s: _spacecraft("ep-sat")(s).constant_thrust.isp_s,
                        lambda s, v: setattr(_spacecraft("ep-sat")(s).constant_thrust, "isp_s", v),
                        100.0, 10000.0, decimals=0, step=100.0, suffix=" s", hint="Higher = less propellant used",
                    ),
                    WizardField(
                        "Propellant", "Propellant on board at the start.",
                        lambda s: _spacecraft("ep-sat")(s).constant_thrust.propellant_kg,
                        lambda s, v: setattr(_spacecraft("ep-sat")(s).constant_thrust, "propellant_kg", v),
                        0.0, 50.0, decimals=2, step=0.1, suffix=" kg", hint="The thrust stops when it is used up",
                    ),
                ],
            ),
            _duration_page("The orbits of the two spacecraft separate with time.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "41_velocity_pointing_with_navigation_errors.json": TemplateWizardSpec(
        template_filename="41_velocity_pointing_with_navigation_errors.json",
        pages=[
            WizardPageSpec(
                title="Navigation error",
                intro="The bounds of the errors on what the flight software is told.",
                fields=[
                    WizardField(
                        "Attitude bound", "The largest attitude error, per axis.",
                        *_navigation_bound("attitude_bound_deg"), 0.0001, 10.0, decimals=4, step=0.01,
                        suffix=" deg", hint="Per axis",
                    ),
                    WizardField(
                        "Rate bound", "The largest body-rate error, per axis.",
                        *_navigation_bound("rate_bound_deg_s"), 0.00001, 1.0, decimals=5, step=0.001,
                        suffix=" deg/s", hint="Per axis; the largest effect on pointing",
                    ),
                ],
            ),
            _short_duration_page("One orbit is about 0.07 days."),
        ],
    ),
    "42_tabular_atmosphere_and_lifetime.json": TemplateWizardSpec(
        template_filename="42_tabular_atmosphere_and_lifetime.json",
        pages=[
            _sun_synchronous_orbit_page("Lower orbits feel more drag; the table stops at 499.5 km."),
            WizardPageSpec(
                title="Spacecraft",
                intro="Mass and size set how strongly drag slows the satellite.",
                fields=[
                    WizardField(
                        "Drag area", "Cross-sectional area facing the flow.",
                        lambda s: _sc(s).drag_area_m2, lambda s, v: setattr(_sc(s), "drag_area_m2", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" m^2", hint="Bigger = more drag",
                    ),
                ],
            ),
            _duration_page("Longer runs show more decay.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "43_3d_model_cylinders_spheres_and_mesh.json": TemplateWizardSpec(
        template_filename="43_3d_model_cylinders_spheres_and_mesh.json",
        pages=[
            WizardPageSpec(
                title="3D model",
                intro="The parts give the spacecraft's mass, center of mass and inertia.",
                fields=[
                    WizardField(
                        "Magnetometer position", "Where the magnetometer sphere sits along x, at the boom's tip.",
                        lambda s: _model_part(s, "magnetometer").position_b_m[0],
                        lambda s, v: _set_model_part(s, "magnetometer", lambda part: _set_part_x(part, v)),
                        0.5, 3.0, decimals=3, step=0.1, suffix=" m", hint="Farther out: more inertia about y and z",
                    ),
                    WizardField(
                        "Camera body mass", "The mass of the imported camera's box.",
                        lambda s: _model_part(s, "camera body").mass_kg,
                        lambda s, v: _set_model_part(s, "camera body", lambda part: setattr(part, "mass_kg", v)),
                        0.0, 50.0, decimals=2, step=0.5, suffix=" kg", hint="Moves the center of mass",
                    ),
                ],
            ),
            _duration_page("Without control the disturbances turn it slowly.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "44_monte_carlo_attitude_inertia_rate_srp_density.json": TemplateWizardSpec(
        template_filename="44_monte_carlo_attitude_inertia_rate_srp_density.json",
        pages=[
            WizardPageSpec(
                title="Monte Carlo batch",
                intro="Each run draws its attitude, rate, inertia, SRP coefficient and density scale.",
                fields=[
                    WizardField(
                        "Number of runs", "More runs give smoother statistics and smaller chance correlations.",
                        lambda s: float(s.monte_carlo.num_runs),
                        lambda s, v: setattr(s.monte_carlo, "num_runs", int(round(v))),
                        1.0, 1000.0, decimals=0, step=5.0, kind="int", hint="About 3 s a run",
                    ),
                    WizardField(
                        "Batch seed", "The draws come from this number: another seed, other draws.",
                        lambda s: float(s.monte_carlo.seed),
                        lambda s, v: setattr(s.monte_carlo, "seed", int(round(v))),
                        0.0, 2147483647.0, decimals=0, step=1.0, kind="int", hint="Same seed, same draws",
                    ),
                    WizardField(
                        "Body rate spread", "1-sigma of the rate added to the nominal one, on each axis.",
                        *_dispersion_value("angular_rate_bn_b", "std_deviation"), 0.0, 10.0, decimals=3, step=0.1,
                        suffix=" deg/s", hint="1-sigma, each axis",
                    ),
                    WizardField(
                        "Density scale, low", "The lowest scale on the atmosphere's density a run can draw.",
                        *_dispersion_value("density_scale", "bounds", 0), 0.0, 5.0, decimals=2, step=0.05,
                        hint="Each run draws between low and high",
                    ),
                    WizardField(
                        "Density scale, high", "The highest scale on the atmosphere's density a run can draw.",
                        *_dispersion_value("density_scale", "bounds", 1), 0.0, 5.0, decimals=2, step=0.05,
                        hint="Must stay above the low end",
                    ),
                ],
            ),
            _short_duration_page("Half an orbit is about 0.03 days."),
        ],
    ),
    "45_solar_activity_past_104_days.json": TemplateWizardSpec(
        template_filename="45_solar_activity_past_104_days.json",
        pages=[
            _sun_synchronous_orbit_page("Lower orbits feel more drag and more of the Sun's activity."),
            WizardPageSpec(
                title="Spacecraft",
                intro="Mass and size set how strongly drag slows the satellite.",
                fields=[
                    WizardField(
                        "Drag area", "Cross-sectional area facing the flow.",
                        lambda s: _sc(s).drag_area_m2, lambda s, v: setattr(_sc(s), "drag_area_m2", v),
                        0.01, 100.0, decimals=2, step=0.1, suffix=" m^2", hint="Bigger = more drag",
                    ),
                ],
            ),
            _duration_page("Past 100 days the run is chained in segments of 90 days.", SimSettings._MAX_DURATION_DAYS),
        ],
    ),
    "46_mission_sequence_control_flow.json": TemplateWizardSpec(
        template_filename="46_mission_sequence_control_flow.json",
        pages=[
            WizardPageSpec(
                title="Orbit raise",
                intro="The while loop fires until the target altitude; the if checks it.",
                fields=[
                    WizardField(
                        "Target altitude", "The altitude the while loop fires to, and the if checks.",
                        _raise_target_km, _set_raise_target_km,
                        401.0, 2000.0, decimals=1, step=10.0, suffix=" km", hint="It starts at 400 km",
                    ),
                    WizardField(
                        "Thrust", "The thrust that \"Thruster on\" sets.",
                        lambda s: _thruster_on(s).params["value"] * 1000.0, _set_raise_thrust_mn,
                        0.1, 1000.0, decimals=2, step=1.0, suffix=" mN", hint="Less thrust: more loop steps",
                    ),
                ],
            ),
        ],
    ),
    "47_sensor_faults.json": TemplateWizardSpec(
        template_filename="47_sensor_faults.json",
        pages=[
            WizardPageSpec(
                title="Faults",
                intro="faulty-sat's magnetometer z axis spikes; its thermal sensor is stuck.",
                fields=[
                    WizardField(
                        "Spike probability", "The chance that a magnetometer reading on the faulty axis spikes.",
                        lambda s: float(_faulty_sensor("mag-1")(s).params["spike_probability"]),
                        lambda s, v: _faulty_sensor("mag-1")(s).params.__setitem__("spike_probability", v),
                        0.0, 1.0, decimals=3, step=0.01, hint="Per sample",
                    ),
                    WizardField(
                        "Spike amount", "A spiking reading is the field times this.",
                        lambda s: float(_faulty_sensor("mag-1")(s).params["spike_amount"]),
                        lambda s, v: _faulty_sensor("mag-1")(s).params.__setitem__("spike_amount", v),
                        -10.0, 10.0, decimals=2, step=0.5, hint="1: no spike",
                    ),
                    WizardField(
                        "Stuck temperature", "What faulty-sat's thermal sensor reads, whatever its temperature.",
                        lambda s: float(_faulty_sensor("therm-1")(s).params["measurement_stuck_value_c"]),
                        lambda s, v: _faulty_sensor("therm-1")(s).params.__setitem__("measurement_stuck_value_c", v),
                        -100.0, 150.0, decimals=1, step=5.0, suffix=" C", hint="The true one is in healthy-sat's",
                    ),
                ],
            ),
            _short_duration_page("Shadow starts at about minute 25; an orbit is about 0.07 days."),
        ],
    ),
    "48_eo_detailed_thermal.json": TemplateWizardSpec(
        template_filename="48_eo_detailed_thermal.json",
        pages=[
            WizardPageSpec(
                title="Thermal",
                intro="Run › Thermal solves the five cases on the run; the cold safe mode tests these.",
                fields=[
                    WizardField(
                        "Battery heaters", "The power of each battery string's thermostatic heater.",
                        _battery_heater_w, _set_battery_heater_w,
                        0.0, 50.0, decimals=1, step=0.5, suffix=" W", hint="Run › Thermal sizes them",
                    ),
                    WizardField(
                        "Tank heater", "The constant power of the propellant tank's heater.",
                        lambda s: _dissipation(s, "tank heater").power_w,
                        lambda s, v: setattr(_dissipation(s, "tank heater"), "power_w", v),
                        0.0, 20.0, decimals=1, step=0.5, suffix=" W", hint="2 W leaves the tank cold in safe mode",
                    ),
                ],
            ),
            _duration_page("The thermal cases are orbit-periodic: a longer run adds orbits, not accuracy.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "49_relay_crosslinks_and_doppler.json": TemplateWizardSpec(
        template_filename="49_relay_crosslinks_and_doppler.json",
        pages=[
            WizardPageSpec(
                title="Link to the relay",
                intro="eo-sat sends its data to relay-geo at 26 GHz whenever the two see each other.",
                fields=[
                    WizardField(
                        "Data rate", "What leo-to-relay sends while it closes.",
                        lambda s: _link(s, "leo-to-relay").data_rate_bps * 1.0e-6,
                        lambda s, v: setattr(_link(s, "leo-to-relay"), "data_rate_bps", v * 1.0e6),
                        0.1, 1000.0, decimals=1, step=10.0, suffix=" Mbit/s", hint="Double it: 3 dB less margin",
                    ),
                    WizardField(
                        "Grazing altitude", "How far above the Earth's surface the ray to the relay must pass.",
                        lambda s: _link(s, "leo-to-relay").grazing_altitude_km,
                        lambda s, v: setattr(_link(s, "leo-to-relay"), "grazing_altitude_km", v),
                        0.0, 1000.0, decimals=0, step=10.0, suffix=" km", hint="More: shorter contacts",
                    ),
                ],
            ),
            _duration_page("The Earth hides the relay for about 40 min of every 95 min orbit.",
                           SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "50_sun_earth_l2_halo_orbit.json": TemplateWizardSpec(
        template_filename="50_sun_earth_l2_halo_orbit.json",
        pages=[
            WizardPageSpec(
                title="Halo orbit",
                intro="observatory starts on the periodic halo orbit of this height around L2.",
                fields=[
                    WizardField(
                        "Amplitude", "The halo's largest distance above the ecliptic plane.",
                        lambda s: s.spacecraft[0].orbit.libration_amplitude_km,
                        lambda s, v: setattr(s.spacecraft[0].orbit, "libration_amplitude_km", v),
                        1.0, LIBRATION_MAX_AMPLITUDE_KM[("sun_earth", "L2")], decimals=0, step=10000.0,
                        suffix=" km", hint="Larger: a slightly shorter period",
                    ),
                    WizardField(
                        "Phase", "Where on the orbit it starts: 0° is where it crosses the Sun-Earth line beyond L2.",
                        lambda s: s.spacecraft[0].orbit.libration_phase_deg,
                        lambda s, v: setattr(s.spacecraft[0].orbit, "libration_phase_deg", v),
                        0.0, 360.0, decimals=1, step=10.0, suffix=" deg", hint="180°: the crossing on the Earth side",
                    ),
                ],
            ),
            _duration_page("Without station keeping it leaves the orbit at about day 130.",
                           SimSettings._MAX_DURATION_DAYS),
        ],
    ),
    "51_sun_tracking_solar_arrays.json": TemplateWizardSpec(
        template_filename="51_sun_tracking_solar_arrays.json",
        pages=[
            WizardPageSpec(
                title="Array drives",
                intro="wing-1 turns about one axis; wing-2 about two, between its end stops.",
                fields=[
                    WizardField(
                        "wing-1 drive power", "What wing-1's drive draws from the battery while it tracks.",
                        lambda s: _sc(s).solar_arrays[0].drive_power_w,
                        lambda s, v: setattr(_sc(s).solar_arrays[0], "drive_power_w", v),
                        0.0, 100.0, decimals=1, step=1.0, suffix=" W", hint="0 W: 12 Wh more in the battery",
                    ),
                    WizardField(
                        "wing-2 elevation limit", "The farthest wing-2's second axis tips it about its hinge line.",
                        lambda s: _sc(s).solar_arrays[1].drive_elevation_limit_deg,
                        lambda s, v: setattr(_sc(s).solar_arrays[1], "drive_elevation_limit_deg", v),
                        1.0, 90.0, decimals=1, step=5.0, suffix=" deg",
                        hint="Below 18° it cannot face the Sun fully",
                    ),
                    WizardField(
                        "wing-2 end stops", "wing-2's drive turns only between minus and plus this angle.",
                        lambda s: _sc(s).solar_arrays[1].drive_max_angle_deg,
                        lambda s, v: _set_symmetric_stops(_sc(s).solar_arrays[1], v),
                        10.0, 180.0, decimals=1, step=10.0, suffix=" deg", hint="Narrower: it waits longer at a stop",
                    ),
                ],
            ),
            _duration_page("wing-2 turns back from its stop about once an orbit.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "52_microsat_detumble_after_separation.json": TemplateWizardSpec(
        template_filename="52_microsat_detumble_after_separation.json",
        pages=[
            WizardPageSpec(
                title="Detumble",
                intro="The torque rods take out the tumble, then the wheels take over.",
                fields=[
                    WizardField(
                        "End below rate", "The body rate at which the detumble ends.",
                        lambda s: _sc(s).detumble.until_rate_deg_s,
                        lambda s, v: setattr(_sc(s).detumble, "until_rate_deg_s", v),
                        0.05, 5.0, decimals=2, step=0.1, suffix=" °/s", hint="Lower: a longer detumble",
                    ),
                    WizardField(
                        "Hold time", "How long the rate must stay below the limit before the wheels take over.",
                        lambda s: _sc(s).detumble.hold_s,
                        lambda s, v: setattr(_sc(s).detumble, "hold_s", v),
                        0.0, 3600.0, decimals=0, step=30.0, suffix=" s", hint="Longer: a calmer start for the wheels",
                    ),
                    WizardField(
                        "Torque rod dipole", "The largest dipole of each of the three torque rods.",
                        lambda s: _rods(s)[0].params["max_dipole_a_m2"],
                        lambda s, v: [rod.params.__setitem__("max_dipole_a_m2", v) for rod in _rods(s)],
                        0.5, 50.0, decimals=1, step=1.0, suffix=" A·m²", hint="Smaller: a longer detumble",
                    ),
                ],
            ),
            _duration_page("The detumble ends at about 73 min.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "53_robotic_arm_catches_a_satellite.json": TemplateWizardSpec(
        template_filename="53_robotic_arm_catches_a_satellite.json",
        pages=[
            WizardPageSpec(
                title="Catch and release",
                intro="The satellite flies to the gripper, and the arm holds it until it lets go.",
                fields=[
                    WizardField(
                        "Closing speed", "How fast the satellite comes along the last 2 m to the gripper.",
                        lambda s: s.dockings[0].approach.closing_speed_m_s,
                        lambda s, v: setattr(s.dockings[0].approach, "closing_speed_m_s", v),
                        0.015, 0.1, decimals=3, step=0.005, suffix=" m/s", hint="Faster: more load in the arm at the catch",
                    ),
                    WizardField(
                        "Release time", "When the arm lets go, from the start of the run.",
                        lambda s: s.dockings[0].release_at_s,
                        lambda s, v: setattr(s.dockings[0], "release_at_s", v),
                        900.0, 100000.0, decimals=0, step=60.0, suffix=" s", hint="After the end of the run: it keeps the satellite",
                    ),
                    WizardField(
                        "Arm stiffness", "The frequency at which the motors of the three hinges hold the arm alone.",
                        lambda s: _sc(s).hinged_segments[0].drive_frequency_hz,
                        lambda s, v: [setattr(hinge, "drive_frequency_hz", v) for hinge in _sc(s).hinged_segments],
                        0.03, 0.3, decimals=2, step=0.05, suffix=" Hz", hint="Lower: the satellite swings more on the arm",
                    ),
                ],
            ),
            _duration_page("The arm lets go at 29 min.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
    "54_separation_and_solar_array_deployment.json": TemplateWizardSpec(
        template_filename="54_separation_and_solar_array_deployment.json",
        pages=[
            WizardPageSpec(
                title="Separation and wings",
                intro="The carrier pushes the satellite away, and the satellite then opens its wings.",
                fields=[
                    WizardField(
                        "Separation speed", "How fast the two spacecraft move apart after the push.",
                        lambda s: s.dockings[0].separation_speed_m_s,
                        lambda s, v: setattr(s.dockings[0], "separation_speed_m_s", v),
                        0.01, 0.5, decimals=2, step=0.01, suffix=" m/s", hint="Faster: a longer way from the carrier when the wings open",
                    ),
                    WizardField(
                        "Wings open at", "When the hinges of the wings let go, from the start of the run.",
                        lambda s: s.spacecraft[1].hinged_segments[0].moves[0][0],
                        lambda s, v: [setattr(hinge, "moves", [[v, 0.0]]) for hinge in s.spacecraft[1].hinged_segments],
                        180.0, 1500.0, decimals=0, step=60.0, suffix=" s", hint="After the release at 120 s",
                    ),
                    WizardField(
                        "Hinge springs", "The frequency of the spring of each hinge with the panels that it moves.",
                        lambda s: s.spacecraft[1].hinged_segments[0].drive_frequency_hz,
                        lambda s, v: [setattr(hinge, "drive_frequency_hz", v) for hinge in s.spacecraft[1].hinged_segments],
                        0.01, 0.05, decimals=2, step=0.01, suffix=" Hz", hint="Higher: the wings open faster, with more torque",
                    ),
                ],
            ),
            _duration_page("The wings are open at about 9 min.", SimSettings._MAX_SINGLE_RUN_DAYS),
        ],
    ),
}


def _rods(scenario) -> list:
    """The first spacecraft's magnetic torque rods (template 52's wizard)."""
    return [a for a in _sc(scenario).actuators if a.kind == "magnetic_torque_rod"]


def get_wizard_spec(template_filename: str) -> TemplateWizardSpec | None:
    """``None`` means this template has no curated wizard yet -- callers
    (``LoadScenarioWidget``) fall back to the plain "Open Template" flow,
    exactly as they did before this feature existed.
    """
    return _SPECS.get(template_filename)


class _WizardRow(QWidget):
    """A field and its one-line hint beside it. Where the hint would wrap
    to more than two lines beside the field, it goes under the field: on
    a screen 800 px wide the dialog now stays on the screen (audit 2026-12
    VC-02), and beside the field the hint had 64 px, seven lines."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        QBoxLayout(QBoxLayout.Direction.LeftToRight, self)
        # Expanding: the form (ExpandingFieldsGrow) gives the row the whole field column, under the field too,
        # so the row learns when there is room beside the field again.
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.hint: QLabel | None = None

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        layout = self.layout()
        if self.hint is None:
            return
        lead = sum(read_layout_item(layout, lambda item: item.sizeHint().width(), index) + layout.spacing()
                   for index, widget in enumerate(layout_item_widgets(layout))
                   if widget is not self.hint)  # [px] the field(s) and the gap
        room = event.size().width() - lead  # [px] beside the field
        metrics = self.hint.fontMetrics()
        text = metrics.boundingRect(QRect(0, 0, max(room, 1), 0), int(Qt.TextFlag.TextWordWrap), self.hint.text())
        across, down = QBoxLayout.Direction.LeftToRight, QBoxLayout.Direction.TopToBottom
        direction = across if text.width() <= room and text.height() <= 2 * metrics.lineSpacing() else down
        if layout.direction() != direction:
            layout.setDirection(direction)
            layout.setGeometry(self.rect())  # the hint at its new width now; activate() here re-entered the dialog's resize


class _WizardFieldPage(QFrame):
    """One section's fields (a curated page, or a generated one), drawn
    as a compact card on the dialog's single scrolling page."""

    def __init__(self, page_spec: WizardPageSpec, scenario: Scenario, parent=None, heading_text: str = ""):
        super().__init__(parent)
        self.setObjectName("wizardSection")
        set_role(self, role="card")
        self._title = page_spec.title
        self._scenario = scenario
        self._fields = page_spec.fields
        self._boxes: list = []
        self._initial: list = []
        self._rows: list = []  # (field row index, help row index or None) per field
        self._group_rows: list = []  # (heading row index, group name)
        self._labels: list[QLabel] = []  # each field row's label (the dialog gives them one width)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        outer.setSpacing(SPACE["xs"])
        heading = QLabel(heading_text or page_spec.title)
        set_role(heading, role="section-title")
        outer.addWidget(heading)
        if page_spec.intro:
            intro = QLabel(page_spec.intro)
            intro.setWordWrap(True)
            set_role(intro, tone="secondary")
            outer.addWidget(intro)
        self._form = QFormLayout()
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self._form.setHorizontalSpacing(FORM_SPACING["label"])
        # A row too wide for the dialog puts its field under the label instead of
        # forcing sideways scrolling (large fonts, high DPI, the Windows CI).
        self._form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self._form.setVerticalSpacing(FORM_SPACING["row"])
        outer.addLayout(self._form)

        group = None
        row_box_layout = None
        previous_vector = None
        for field_spec in self._fields:
            if field_spec.group and field_spec.group != group:
                group = field_spec.group
                group_label = QLabel(group)
                set_role(group_label, role="heading")
                self._group_rows.append((self._form.rowCount(), group))
                self._form.addRow(group_label)
            value = field_spec.get(scenario)
            if field_spec.kind == "bool":
                box = QCheckBox()
                box.setChecked(bool(value))
            else:
                box = PreciseDoubleSpinBox()
                box.setRange(field_spec.minimum, field_spec.maximum)
                box.setDecimals(0 if field_spec.kind == "int" else field_spec.decimals)
                box.setSingleStep(field_spec.step)
                # The unit typeset as the forms show it (" m^2" -> " m²", M4a).
                style_number(box, field_spec.suffix.strip() or None)
                if field_spec.component:
                    box.setPrefix(f"{field_spec.component}  ")
                box.setValue(value)
                # A fixed, readable width: the size hint is computed from the
                # range (+/-1e15 for a generated field), and stretching every
                # box across the dialog wasted space and hurt scanning.
                # A long number in a row of three takes the room it needs while there is room (LK-5: "Ixx 33.36249091 k").
                text = box.fontMetrics().horizontalAdvance(box.text()) + CONTROL_HEIGHT["default"] + SPACE["xl"]
                box.setMinimumWidth(150 if field_spec.vector_key else 200)
                box.setMaximumWidth(min(200, max(150, text)) if field_spec.vector_key else 200)
            box.setToolTip(field_spec.help_text)
            label = QLabel(field_spec.label)
            label.setToolTip(field_spec.help_text)
            self._labels.append(label)
            # The form puts a label at the top of its row; with a box-tall
            # label and the box pinned to the top too, the label's text lines
            # up with the value instead of sitting above it.
            label.setMinimumHeight(box.sizeHint().height())
            label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            help_row = None
            if field_spec.vector_key and field_spec.vector_key == previous_vector:
                row_box_layout.addWidget(box)  # same vector: one row
                field_row = self._rows[-1][0]
            else:
                field_row = self._form.rowCount()
                # The field, then (for curated fields) its help text to the
                # RIGHT on the same row, using the width instead of a
                # narrow wrapped column underneath.
                holder = _WizardRow()
                # Scoped to the holder itself: an unscoped rule cascaded to
                # the spin box inside and erased its border, so the values
                # no longer looked editable (real user feedback).
                holder.setObjectName("wizardRow")
                row_box_layout = holder.layout()
                row_box_layout.setContentsMargins(0, 0, 0, 0)
                row_box_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
                row_box_layout.addWidget(box)
                if field_spec.inline_hint:
                    # One short line in normal-size type, centred on the box;
                    # the full explanation is the tooltip.
                    help_label = QLabel(field_spec.inline_hint)
                    # Wraps only when the dialog is too narrow for one line (large fonts, high DPI,
                    # the Windows CI): the card then shrinks instead of scrolling sideways.
                    help_label.setWordWrap(True)
                    help_label.setToolTip(field_spec.help_text)
                    help_label.setMinimumHeight(box.sizeHint().height())
                    help_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                    set_role(help_label, tone="secondary")
                    row_box_layout.addSpacing(SPACE["md"])
                    row_box_layout.addWidget(help_label, 1)
                    holder.hint = help_label
                self._form.addRow(label, holder)
            previous_vector = field_spec.vector_key or None
            self._rows.append((field_row, help_row))
            self._boxes.append(box)
            self._initial.append(self._box_value(field_spec, box))

    def title(self) -> str:
        return self._title

    def labels(self) -> list[QLabel]:
        """The labels of the field rows (not the group headings)."""
        return list(self._labels)

    def filter(self, text: str) -> int:
        """Show only fields whose label or device group (or the section
        title) contains ``text``; returns how many are shown."""
        text = text.strip().lower()
        section_match = not text or text in self._title.lower()
        shown = 0
        visible_groups = set()
        for field_spec, (field_row, help_row) in zip(self._fields, self._rows):
            visible = (section_match or text in field_spec.label.lower()
                       or text in field_spec.group.lower())
            self._form.setRowVisible(field_row, visible)
            if help_row is not None:
                self._form.setRowVisible(help_row, visible)
            if visible:
                visible_groups.add(field_spec.group)
            shown += visible
        for row, group in self._group_rows:
            self._form.setRowVisible(row, group in visible_groups)
        return shown

    @staticmethod
    def _box_value(field_spec: WizardField, box):
        if field_spec.kind == "bool":
            return box.isChecked()
        if field_spec.kind == "int":
            return int(round(box.value()))
        return box.value()

    def apply_to_scenario(self) -> None:
        """Writes every field the user CHANGED back into the Scenario this
        section was built from -- called on OK (see
        TemplateCustomizeWizard.accept()), not live on every edit.
        Unchanged fields are left alone, so a derived curated field (e.g.
        '18's altitude, which moves two settings) can never be overwritten
        by an untouched one.
        """
        for field_spec, box, initial in zip(self._fields, self._boxes, self._initial):
            value = self._box_value(field_spec, box)
            if value != initial:
                field_spec.set(self._scenario, value)


def _paths_set_by(spec: TemplateWizardSpec, scenario: Scenario) -> set:
    """Setting paths a curated field changes, found by nudging each field
    on a copy -- these are left off the generated pages so no setting is
    offered twice."""
    paths = setting_paths(scenario)
    base = {path: get_setting(scenario, path) for path in paths}
    touched = set()
    for page in spec.pages:
        for field_spec in page.fields:
            trial = Scenario.from_dict(scenario.to_dict())
            value = field_spec.get(trial)
            try:
                field_spec.set(trial, (not value) if field_spec.kind == "bool" else value * 1.37 + 0.11)
            except (ValueError, TypeError, ZeroDivisionError):
                continue
            touched |= {path for path in paths if get_setting(trial, path) != base[path]}
    return touched


class TemplateCustomizeWizard(QDialog):
    """Customize a template before opening it: every section (the
    template's curated key settings first, then every other setting
    grouped by spacecraft and component -- see gui.wizard_settings) as
    compact cards on ONE scrolling page, with a table of contents on the
    left (click to jump; it follows the scroll) and a filter box. Built
    from a COPY of ``base_scenario`` (see this module's own docstring) --
    call :meth:`result_scenario` after ``exec()`` returns ``Accepted``.

    Real UX feedback shaped this: the curated pages alone were "very
    incomplete"; stepping through 16 pages with Next was no better; and
    showing one section at a time left a one-field section ("Reaction
    wheels") as a nearly empty dialog with an 800 px wide field.
    """

    def __init__(self, base_scenario: Scenario, spec: TemplateWizardSpec, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Customize: {base_scenario.name}")
        self._scenario = Scenario.from_dict(base_scenario.to_dict())
        self._field_pages: list[_WizardFieldPage] = []
        self._current_index = 0
        self._jumping = False  # show_page moves the view

        generated = build_all_settings_pages(self._scenario, exclude=_paths_set_by(spec, self._scenario))
        self._sections = QListWidget()
        self._sections.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._sections.setItemDelegate(RowHeightDelegate(self._sections))  # the theme's row height (UI-47)
        self._list_rows: list[int] = []  # list row of each section, in section order
        self._groups: list[tuple] = []  # (heading row, [section indices]) for each heading
        self._headings: list[QLabel] = []  # heading label above each group's first card

        sections_widget = QWidget()
        self._sections_layout = QVBoxLayout(sections_widget)
        self._sections_layout.setContentsMargins(0, 0, SPACE["sm"], 0)
        self._sections_layout.setSpacing(SPACE["md"])

        def add_heading(text: str) -> None:
            self._groups.append((self._sections.count(), []))
            item = QListWidgetItem(text)
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            font = item.font()
            font.setBold(True)
            item.setFont(font)
            self._sections.addItem(item)
            heading = QLabel(text)
            set_role(heading, role="page-title")
            self._sections_layout.addWidget(heading)
            self._headings.append(heading)

        def add_section(page_spec: WizardPageSpec, list_text: str) -> None:
            page = _WizardFieldPage(page_spec, self._scenario, self, heading_text=list_text)
            self._field_pages.append(page)
            self._sections_layout.addWidget(page)
            self._list_rows.append(self._sections.count())
            self._groups[-1][1].append(len(self._field_pages) - 1)
            item = QListWidgetItem("    " + list_text)
            item.setData(Qt.ItemDataRole.UserRole, len(self._field_pages) - 1)
            self._sections.addItem(item)

        add_heading("Key settings")
        for page_spec in spec.pages:
            add_section(page_spec, page_spec.title)
        group = None
        for page_spec in generated:
            owner, _, section = page_spec.title.partition(": ")
            heading, text = (owner, section) if section else ("Scenario", owner)
            if heading != group:
                add_heading(heading)
                group = heading
            add_section(page_spec, text[:1].upper() + text[1:])
        self._sections_layout.addStretch(1)
        # One label width on the whole page, so the fields of every section line up (UI audit UI-47).
        labels = [label for page in self._field_pages for label in page.labels()]
        label_width = max((label.sizeHint().width() for label in labels), default=0)
        for label in labels:
            label.setMinimumWidth(label_width)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setWidget(sections_widget)
        self._scroll.verticalScrollBar().valueChanged.connect(self._on_scrolled)

        self._filter = QLineEdit()
        self._filter.setPlaceholderText("Filter settings, for example 'correction'")
        self._filter.setClearButtonEnabled(True)
        self._filter.textChanged.connect(self._on_filter_changed)
        self._sections.itemClicked.connect(self._on_section_clicked)
        self._select_list_row(0)

        hint = QLabel("Change any setting, then open the result in the editor. The template file itself "
                      "is never changed.")
        hint.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Open in editor")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        left = QVBoxLayout()
        left.setSpacing(SPACE["sm"])
        left.addWidget(self._filter)
        left.addWidget(self._sections)
        body = QHBoxLayout()
        body.setSpacing(SPACE["lg"])
        body.addLayout(left)
        body.addWidget(self._scroll, 1)
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["md"])
        layout.addWidget(hint)
        layout.addLayout(body)
        layout.addWidget(buttons)

        list_width = min(self._sections.sizeHintForColumn(0) + 40, 260)
        self._list_width = list_width  # [px] the section list's width when there is room (_fit_list)
        self._sections.setFixedWidth(list_width)
        self._filter.setFixedWidth(list_width)
        widest = max((p.sizeHint().width() for p in self._field_pages), default=0)
        self.resize(min(max(760, list_width + widest + 70), 1100), 680)

    _LIST_MIN_WIDTH = 160  # [px] the narrowest the section list gets, its names elided

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit_list()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._fit_list()  # polished now: the fields' own minimum is final, and the screen fit is done

    def _fit_list(self) -> None:
        """A dialog narrowed to fit the screen (audit 2026-12 VC-02) takes
        the room from the section list first, down to _LIST_MIN_WIDTH, so the
        fields keep the width they need and do not scroll sideways (K-10)."""
        for _ in range(3):  # measured, not estimated: the scroll bar and the margins come from the style
            self.layout().activate()
            lack = self._scroll.widget().minimumSizeHint().width() - self._scroll.viewport().width()  # [px]
            width = max(self._LIST_MIN_WIDTH, min(self._list_width, self._sections.width() - lack))
            if width == self._sections.width():
                return
            self._sections.setFixedWidth(width)
            self._filter.setFixedWidth(width)

    # -- section access (kept small and explicit for callers/tests) ------
    def pageIds(self) -> list[int]:  # noqa: N802 -- mirrors the old QWizard API
        return list(range(len(self._field_pages)))

    def page(self, page_id: int) -> _WizardFieldPage:
        return self._field_pages[page_id]

    def current_page(self) -> _WizardFieldPage:
        return self._field_pages[self._current_index]

    def show_page(self, page_id: int) -> None:
        """Scroll section ``page_id`` to the top and highlight it."""
        self._current_index = page_id
        self._select_list_row(page_id)
        self._scroll.widget().layout().activate()
        # This section is current, whatever the scroll position works out to. Not with the bar's signals blocked: the
        # scroll area itself moves by them, and a click on a section then scrolled nothing (LK-5).
        self._jumping = True
        self._scroll.verticalScrollBar().setValue(self._field_pages[page_id].y())
        self._jumping = False

    def _select_list_row(self, page_id: int) -> None:
        if self._list_rows:
            self._sections.blockSignals(True)
            self._sections.setCurrentRow(self._list_rows[page_id])
            self._sections.blockSignals(False)

    def _on_section_clicked(self, item) -> None:
        index = item.data(Qt.ItemDataRole.UserRole)
        if index is not None:
            self.show_page(index)

    def _on_scrolled(self, value: int) -> None:
        """Keep the table of contents on the section at the top of the view."""
        if self._jumping:
            return
        visible = [i for i, page in enumerate(self._field_pages) if not page.isHidden()]
        current = next((i for i in reversed(visible) if self._field_pages[i].y() <= value + 20),
                       visible[0] if visible else 0)
        if current != self._current_index:
            self._current_index = current
            self._select_list_row(current)

    def _on_filter_changed(self, text: str) -> None:
        first_match = None
        for index, page in enumerate(self._field_pages):
            shown = page.filter(text)
            page.setVisible(shown > 0)
            self._sections.item(self._list_rows[index]).setHidden(shown == 0)
            if shown and first_match is None:
                first_match = index
        for (heading_row, section_indices), heading in zip(self._groups, self._headings):
            hidden = all(self._sections.item(self._list_rows[i]).isHidden() for i in section_indices)
            self._sections.item(heading_row).setHidden(hidden)
            heading.setVisible(not hidden)
        if first_match is not None:
            self.show_page(first_match)

    def accept(self) -> None:
        for page in self._field_pages:
            page.apply_to_scenario()
        super().accept()

    def result_scenario(self) -> Scenario:
        return self._scenario
