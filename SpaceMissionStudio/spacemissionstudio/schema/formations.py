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

"""Formation flying and relative navigation in the scenario file: phasing
keeping, ROE formations, optical navigation and landmark navigation.
``schema.scenario`` re-exports every name (audit CQ-08)."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .base import _finite_vector, _require


# PhasingKeepingConfig.control_law values: the drift-orbit controller
# (engine.orbit_maintenance) or one of Basilisk's formationFlying laws
# (engine.formation_control).
PHASING_CONTROL_LAWS = ("drift_orbit", "mean_oe", "hill_pd")


@dataclass
class PhasingKeepingConfig:
    """Constellation-wide phasing maintenance: holds this (follower)
    spacecraft's along-track separation from a ``chief_spacecraft`` at a
    target value via a drift-orbit maneuver (a temporary semi-major-axis
    offset, natural drift, then a restoring burn) --
    ``engine.orbit_maintenance.PhasingKeepingController``, ported from
    ``../missionAnalysis``'s controller of the same name. Built for
    exactly the constellations ``engine.constellation`` generates (a set
    of co-planar, same-altitude satellites), but works for any two
    spacecraft sharing an orbital plane and altitude.

    Requires ``station_keeping`` to ALSO be set on this same spacecraft:
    phasing and altitude-keeping share ONE physical thruster and
    propellant tank (this config deliberately has no
    ``thrust_n``/``isp_s``/``propellant_kg`` fields of its own --
    ``engine.service`` reads those from ``station_keeping`` instead, so
    there is no way for the two to accidentally disagree about the same
    hardware), with altitude-keeping taking priority whenever both want to
    fire on the same tick -- see the controller's own docstring for why.

    On a phasing follower, that ``station_keeping`` block holds altitude
    RELATIVE TO THE CHIEF, not to its own ``target_altitude_km``: it
    mirrors the chief's reboosts, and its ``deadband_km`` is how far below
    the chief's (smoothed) altitude it may fall before a safety reboost.
    Reboosting the two spacecraft independently was a real bug: one lone
    reboost leaves a km-scale semi-major-axis mismatch, which drifts the
    formation apart by degrees per day (see
    ``engine.orbit_maintenance.StationKeepingController``'s
    "Formation-follower mode" docstring). Give the chief its own
    ``station_keeping`` to hold the formation's altitude.

    ``target_separation_km`` is one or more along-track distances [km]
    ahead of the chief; with more than one entry, the target steps through
    them every ``reconfiguration_interval_days`` (holding at the last one
    once the list is exhausted) -- e.g. ``[1000, 500, 100]`` with
    ``reconfiguration_interval_days=90`` tightens the formation baseline
    roughly every 3 months. A single entry holds that separation for the
    whole mission. The remaining fields are maneuver-tuning knobs with
    reasonable ported defaults (``../missionAnalysis/mission_config.py``)
    -- widen ``tolerance_fraction``/``restore_tolerance_fraction`` for
    fewer, larger corrections, or narrow them for tighter formation
    -keeping at the cost of more frequent burns; there is no single
    "correct" answer, it depends on the mission's own ops concept.

    Caveat found by a real crash investigation: give this spacecraft's
    (and its ``chief_spacecraft``'s) orbit a small, deliberate, NONZERO
    ``eccentricity`` (e.g. ``0.001``) rather than exactly ``0.0``.
    ``engine.orbit_maintenance.PhasingKeepingController`` measures each
    spacecraft's along-track phase via ``orbitalMotion.rv2elem()``, which
    only trusts its stable near-circular formula below ``e < 1e-11`` --
    a genuinely circular scenario's real, propagated eccentricity (from
    third-body gravity, or this very controller's own commanded thrust)
    can easily drift just above that extremely tight threshold, at which
    point ``rv2elem()`` silently falls back to a formula that is
    numerically meaningless that close to zero eccentricity, feeding a
    garbage phasing error into this controller. See
    ``SpaceMissionStudio/HISTORY.md``'s "Template '05' crash" writeups for the
    full investigation (bundled template ``05_formation_flying_phasing``
    hit exactly this and was fixed the same way).
    """

    chief_spacecraft: str
    target_separation_km: list  # [km] one or more along-track distances ahead of the chief
    reconfiguration_interval_days: float = 90.0  # [day] only matters if target_separation_km has >1 entry
    tolerance_fraction: float = 0.10  # [-] trigger threshold, as a fraction of the current target separation
    restore_tolerance_fraction: float = 0.02  # [-] "close enough, stop drifting" threshold, same units
    # 3 days: a 50 km repositioning at ~550 km LEO costs ~0.13 m/s; the
    # delta-V of a correction scales roughly as 1 / window (21 days, the
    # old default, took three weeks to close any error).
    correction_window_days: float = 3.0  # [day] target time to null a fresh phasing error
    max_drift_days: float = 90.0  # [day] safety cap on the drift coast phase
    max_delta_semi_major_axis_km: float = 3.0  # [km] safety clamp on the drift-orbit SMA offset
    # Which flight-software law holds the separation (PHASING_CONTROL_LAWS;
    # engine.formation_control). "drift_orbit" is the controller described
    # above; "mean_oe" and "hill_pd" run Basilisk's own formationFlying
    # modules (meanOEFeedback, hillFrameRelativeControl) unmodified, their
    # force limited to this spacecraft's station_keeping thruster. The
    # tolerance, window and drift fields above apply to "drift_orbit" only.
    control_law: str = "drift_orbit"  # one of PHASING_CONTROL_LAWS: drift_orbit, mean_oe, hill_pd
    # meanOEFeedback outputs a force, so its K is this per-kilogram gain
    # times the follower's mass at the start of the run.
    mean_oe_gain: float = 2500.0  # [m^2/s^3] "mean_oe": diagonal of K per kg of spacecraft
    hill_position_gain: float = 2.0e-6  # [1/s^2] "hill_pd": diagonal of K
    hill_velocity_gain: float = 2.0e-3  # [1/s] "hill_pd": diagonal of P

    def validate(self, spacecraft_name: str) -> None:
        _require(bool(self.chief_spacecraft),
                  f"{spacecraft_name}: phasing_keeping.chief_spacecraft must not be empty")
        _require(self.chief_spacecraft != spacecraft_name,
                  f"{spacecraft_name}: phasing_keeping.chief_spacecraft cannot be the spacecraft itself")
        _require(len(self.target_separation_km) >= 1,
                  f"{spacecraft_name}: phasing_keeping.target_separation_km needs at least one entry")
        _require(all(d > 0 for d in self.target_separation_km),
                  f"{spacecraft_name}: phasing_keeping.target_separation_km entries must all be > 0")
        _require(self.reconfiguration_interval_days >= 0,
                  f"{spacecraft_name}: phasing_keeping.reconfiguration_interval_days must be >= 0")
        _require(0.0 < self.tolerance_fraction,
                  f"{spacecraft_name}: phasing_keeping.tolerance_fraction must be > 0")
        _require(0.0 < self.restore_tolerance_fraction,
                  f"{spacecraft_name}: phasing_keeping.restore_tolerance_fraction must be > 0")
        _require(self.correction_window_days > 0,
                  f"{spacecraft_name}: phasing_keeping.correction_window_days must be > 0")
        _require(self.max_drift_days > 0,
                  f"{spacecraft_name}: phasing_keeping.max_drift_days must be > 0")
        _require(self.max_delta_semi_major_axis_km > 0,
                  f"{spacecraft_name}: phasing_keeping.max_delta_semi_major_axis_km must be > 0")
        _require(self.control_law in PHASING_CONTROL_LAWS,
                  f"{spacecraft_name}: phasing_keeping.control_law {self.control_law!r} must be one of "
                  f"{PHASING_CONTROL_LAWS}")
        for field_name in ("mean_oe_gain", "hill_position_gain", "hill_velocity_gain"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and math.isfinite(value) and value > 0,
                      f"{spacecraft_name}: phasing_keeping.{field_name} must be a finite number > 0")


# RoeFormationConfig.control_law values (engine.roe_formation).
ROE_CONTROL_LAWS = ("impulsive", "continuous")
# The chief's largest eccentricity for ROE formations: the impulsive
# guidance (engine.roe) is the near-circular one.
ROE_MAX_CHIEF_ECCENTRICITY = 0.01  # [-]


@dataclass
class RoeTargetConfig:
    """One ROE target of a :class:`RoeFormationConfig`: from
    ``start_day`` (days after the epoch) on, the follower holds
    ``roe_m``, the six quasi-nonsingular relative orbital elements times
    the chief's semi-major axis (``engine.roe``)."""

    start_day: float = 0.0  # [day] from the epoch
    # [m] a*(da, dlambda, dex, dey, dix, diy): relative semi-major axis,
    # mean longitude, eccentricity vector, inclination vector
    roe_m: list = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0, 0.0, 0.0])


@dataclass
class RoeFormationConfig:
    """Formation flying in relative orbital elements (ROE): this
    (follower) spacecraft holds, or moves between, ROE targets relative to
    ``chief_spacecraft`` (``engine.roe`` for the math,
    ``engine.roe_formation`` for the controllers).

    ``targets`` is a schedule: each entry's ROE apply from its
    ``start_day`` on (the first at day 0); one entry holds that formation,
    more reconfigure it, e.g. an approach from 2 km behind to a passively
    safe helix.

    ``control_law``:

    * ``"impulsive"``: the tool's own guidance. When the mean ROE leave
      ``tolerance_m``, it plans along-track burns (relative semi-major
      axis, eccentricity vector and, for small errors, the mean longitude
      too), a cross-track burn (inclination vector), and for larger
      along-track errors a drift planned with the J2 state transition
      matrix, and fires them as short arcs at sunlit planned arguments of
      latitude. With ``differential_drag`` it estimates how fast drag
      changes the relative semi-major axis, over the last
      ``drag_estimate_window_days``, and sets that axis so the mean
      longitude swings evenly about its target between corrections.
    * ``"continuous"``: Basilisk's ``meanOEFeedback`` (Lyapunov feedback on
      mean equinoctial elements), its target the ROE target turned into
      element differences, refreshed every ``target_refresh_s``.

    Both fire the follower's ``station_keeping`` thruster and use its tank,
    as phasing keeping does; that controller stops holding altitude on its
    own (the ROE controller holds the relative semi-major axis). Needs a
    near-circular chief around Earth with J2 in the dynamics.
    """

    chief_spacecraft: str
    targets: list  # RoeTargetConfig, start_day increasing from 0
    control_law: str = "impulsive"  # one of ROE_CONTROL_LAWS
    # [m] "impulsive": how far each part of the mean ROE may stray before
    # a correction: a*|d(da)|, a*|d(dlambda)|, a*|d(de)|, a*|d(di)|
    tolerance_m: list = field(default_factory=lambda: [2.0, 20.0, 10.0, 10.0])
    correction_window_days: float = 1.0  # [day] "impulsive": time to bring the mean longitude back by drifting
    max_drift_m: float = 100.0  # [m] "impulsive": largest a*|da| held while drifting
    # [-] "impulsive": a burn longer than this fraction of an orbit is split
    # over several orbits, so it stays close to an impulse
    max_burn_fraction_of_orbit: float = 0.1
    # "impulsive": estimate the steady decay of the relative semi-major
    # axis that differential drag causes (from the measured mean ROE) and
    # plan the hold around it, once it is large enough to matter
    differential_drag: bool = True
    drag_estimate_window_days: float = 1.0  # [day] "impulsive": how far back the decay is fitted
    # [m^2/s^3] "continuous": diagonal of K per kg (as phasing_keeping.mean_oe_gain);
    # ten times phasing's default, which leaves metre-scale ROE errors growing
    continuous_gain: float = 25000.0
    target_refresh_s: float = 600.0  # [s] "continuous": how often the element target follows the chief's J2 drift

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: roe_formation"
        _require(bool(self.chief_spacecraft), f"{prefix}.chief_spacecraft must not be empty")
        _require(self.chief_spacecraft != spacecraft_name,
                  f"{prefix}.chief_spacecraft cannot be the spacecraft itself")
        _require(self.control_law in ROE_CONTROL_LAWS,
                  f"{prefix}.control_law {self.control_law!r} must be one of {ROE_CONTROL_LAWS}")
        _require(isinstance(self.targets, list) and len(self.targets) >= 1,
                  f"{prefix}.targets needs at least one entry")
        previous = None
        for index, target in enumerate(self.targets):
            _require(isinstance(target, RoeTargetConfig), f"{prefix}.targets[{index}] must be an ROE target")
            _require(isinstance(target.start_day, (int, float)) and math.isfinite(target.start_day),
                      f"{prefix}.targets[{index}].start_day must be a finite number")
            _require(_finite_vector(target.roe_m, 6),
                      f"{prefix}.targets[{index}].roe_m must be 6 finite numbers [m]")
            if previous is None:
                _require(target.start_day == 0.0, f"{prefix}.targets[0].start_day must be 0")
            else:
                _require(target.start_day > previous,
                          f"{prefix}.targets[{index}].start_day must be later than the one before")
            previous = target.start_day
        _require(_finite_vector(self.tolerance_m, 4) and all(t > 0 for t in self.tolerance_m),
                  f"{prefix}.tolerance_m must be 4 finite numbers > 0 [m]")
        _require(isinstance(self.differential_drag, bool), f"{prefix}.differential_drag must be true or false")
        for field_name in ("correction_window_days", "max_drift_m", "max_burn_fraction_of_orbit",
                           "drag_estimate_window_days", "continuous_gain", "target_refresh_s"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and math.isfinite(value) and value > 0,
                      f"{prefix}.{field_name} must be a finite number > 0")
        _require(self.max_burn_fraction_of_orbit <= 0.5,
                  f"{prefix}.max_burn_fraction_of_orbit must be at most 0.5")


@dataclass
class OpticalNavigationConfig:
    """Optical navigation from the central body's disk (``engine.opnav``
    for the camera geometry, ``engine.optical_navigation`` for the run).

    A camera on the spacecraft sees the central body; every
    ``measurement_interval_s`` the tool computes where the body's disk
    falls on the detector and how large it is, from the true geometry with
    Gaussian pixel noise (no image is rendered: the measurement an image
    processing step would report). Basilisk's ``pixelLineConverter`` turns
    it into a position and ``relativeODuKF`` (an unscented Kalman filter
    with two-body dynamics) estimates position and velocity relative to
    the body. The filter starts from the true state off by one draw of
    ``initial_position_sigma_m`` / ``initial_velocity_sigma_mps`` (seeded).

    The central body must be one the two Basilisk modules know: Earth,
    the Mars barycentre or the Jupiter barycentre, and the Sun must be in
    the run (for the phase angle). In an orbit-only run the camera points
    at the body perfectly; with attitude, the spacecraft's attitude and
    ``camera_mrp_cb`` point it (point the boresight with
    ``locationPointing`` at the central body).
    """

    field_of_view_deg: float = 40.0  # [deg] edge to edge along the image's y (line) axis
    resolution_px: list = field(default_factory=lambda: [512, 512])  # [px] width, height
    # [-] MRP of the camera frame (boresight +z) relative to the body frame
    camera_mrp_cb: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    measurement_interval_s: float = 60.0  # [s] one image this often
    center_noise_px: float = 0.5  # [px] 1 sigma on the disk centre, each axis
    radius_noise_px: float = 0.5  # [px] 1 sigma on the disk radius
    min_radius_px: float = 5.0  # [px] a smaller disk is not used
    max_phase_angle_deg: float = 90.0  # [deg] Sun-body-camera angle above which the image is not used
    initial_position_sigma_m: float = 1000.0  # [m] 1 sigma, each axis: the filter's start and its error
    initial_velocity_sigma_mps: float = 1.0  # [m/s] 1 sigma, each axis
    # [m] and [m/s] 1 sigma of the process noise the filter adds at each of its time updates
    process_noise_position_m: float = 0.1
    process_noise_velocity_mps: float = 1.0e-3
    seed: int = 1  # pixel noise and the initial error

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: optical_navigation"
        for field_name in ("field_of_view_deg", "measurement_interval_s", "min_radius_px", "max_phase_angle_deg",
                           "initial_position_sigma_m", "initial_velocity_sigma_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value > 0, f"{prefix}.{field_name} must be a finite number > 0")
        for field_name in ("center_noise_px", "radius_noise_px", "process_noise_position_m",
                           "process_noise_velocity_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value >= 0, f"{prefix}.{field_name} must be a finite number >= 0")
        _require(self.field_of_view_deg < 180.0, f"{prefix}.field_of_view_deg must be under 180")
        _require(self.max_phase_angle_deg <= 180.0, f"{prefix}.max_phase_angle_deg must be at most 180")
        _require(isinstance(self.resolution_px, list) and len(self.resolution_px) == 2
                 and all(isinstance(n, int) and not isinstance(n, bool) and n >= 16 for n in self.resolution_px),
                 f"{prefix}.resolution_px must be two whole numbers of at least 16 [px]")
        _require(_finite_vector(self.camera_mrp_cb, 3), f"{prefix}.camera_mrp_cb must be 3 finite numbers")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and self.seed >= 0,
                 f"{prefix}.seed must be a whole number >= 0")


@dataclass
class LandmarkNavigationConfig:
    """Navigation from surface landmarks around a small body
    (``engine.landmarks`` for the camera geometry and the filter,
    ``engine.landmark_navigation`` for the run).

    ``landmark_count`` landmarks are placed on facets of the body's shape
    model (area-weighted, seeded). Every ``measurement_interval_s``
    Basilisk's ``pinholeCamera`` reports the whole pixel of each landmark
    it sees (in front of the camera, facing it, on the detector, the Sun
    at least ``min_sun_elevation_deg`` above the landmark's horizon; it
    does not check whether other terrain hides one). The tool's extended
    Kalman filter estimates position and velocity relative to the body
    from them, predicting with the shape's own gravity; it starts from the
    true state off by one draw of the initial sigmas (seeded).

    Needs a small body with ``gravity.polyhedral_gravity`` as the central
    body and the Sun in the run. In an orbit-only run the camera points at
    the body's centre; with attitude, the spacecraft's attitude and
    ``camera_mrp_cb`` point it.
    """

    landmark_count: int = 100
    field_of_view_deg: float = 30.0  # [deg] edge to edge along the image's width (x)
    resolution_px: list = field(default_factory=lambda: [1024, 1024])  # [px] width, height
    # [-] MRP of the camera frame (boresight +z) relative to the body frame
    camera_mrp_cb: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    measurement_interval_s: float = 600.0  # [s] one image this often
    pixel_noise_px: float = 0.0  # [px] 1 sigma added to each pixel coordinate, on top of the rounding
    min_sun_elevation_deg: float = 10.0  # [deg] a landmark in lower light is not seen
    initial_position_sigma_m: float = 100.0  # [m] 1 sigma, each axis: the filter's start and its error
    initial_velocity_sigma_mps: float = 0.05  # [m/s] 1 sigma, each axis
    # [m/s^1.5] spectral density of the filter's white acceleration noise, each axis
    process_noise_mps2_per_sqrt_hz: float = 1.0e-8
    seed: int = 1  # landmark placement, pixel noise and the initial error

    def validate(self, spacecraft_name: str) -> None:
        prefix = f"{spacecraft_name}: landmark_navigation"
        _require(isinstance(self.landmark_count, int) and not isinstance(self.landmark_count, bool)
                 and 1 <= self.landmark_count <= 1000, f"{prefix}.landmark_count must be a whole number from 1 to 1000")
        for field_name in ("field_of_view_deg", "measurement_interval_s", "initial_position_sigma_m",
                           "initial_velocity_sigma_mps"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value > 0, f"{prefix}.{field_name} must be a finite number > 0")
        for field_name in ("pixel_noise_px", "process_noise_mps2_per_sqrt_hz"):
            value = getattr(self, field_name)
            _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                     and value >= 0, f"{prefix}.{field_name} must be a finite number >= 0")
        _require(self.field_of_view_deg < 180.0, f"{prefix}.field_of_view_deg must be under 180")
        value = self.min_sun_elevation_deg
        _require(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
                 and -90.0 <= value < 90.0, f"{prefix}.min_sun_elevation_deg must be from -90 to under 90")
        _require(isinstance(self.resolution_px, list) and len(self.resolution_px) == 2
                 and all(isinstance(n, int) and not isinstance(n, bool) and n >= 16 for n in self.resolution_px),
                 f"{prefix}.resolution_px must be two whole numbers of at least 16 [px]")
        _require(_finite_vector(self.camera_mrp_cb, 3), f"{prefix}.camera_mrp_cb must be 3 finite numbers")
        _require(isinstance(self.seed, int) and not isinstance(self.seed, bool) and self.seed >= 0,
                 f"{prefix}.seed must be a whole number >= 0")
