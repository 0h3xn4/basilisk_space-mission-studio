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

"""The pointing modes of a spacecraft (``fsw_mode``): the parameters of
each, the line that says what it does, and the control gains."""

from __future__ import annotations

from typing import NamedTuple

from ..engine import control_gains
from ..schema.scenario import SUPPORTED_FSW_MODES


class PointingParam(NamedTuple):
    key: str
    required: bool
    example: object
    help_text: str
    # False only for locationPointing's target_body: it and
    # target_ground_station are mutually exclusive (Scenario.validate()
    # enforces exactly one), so "Reset to template" must not fill both at
    # once -- see template_params.
    fill_on_reset: bool = True
    normalizable: bool = True  # False for a 3-vector that is not a direction
    label: str = ""  # short form-row label (gui.param_form.ParamForm)


# One spec per fsw_params key -- drives the Attitude section's form
# (gui.param_form.ParamForm), "Reset to template" and the required-key
# check. Keep in sync with engine.fsw.build_guidance()'s actual
# fsw_params.get()/[...] usage.
MODE_PARAMS: dict[str, list[PointingParam]] = {
    "inertial3D": [
        PointingParam("sigma_R0N", False, [0.0, 0.0, 0.0], "target inertial attitude, MRP [-]",
                      normalizable=False, label="Target attitude (MRP)"),
    ],
    "hillPoint": [],
    "velocityPoint": [],
    "sunSafePoint": [
        PointingParam("sHatBdyCmd", False, [0.0, 0.0, 1.0], "body-frame sun-pointing axis, unit vector [-]",
                      label="Axis to point at the Sun"),
        PointingParam("min_unit_mag", False, 0.1, "minimum sun-sensor signal magnitude to trust [-]",
                      label="Min. sun-sensor signal"),
        PointingParam("sun_axis_spin_rate_rad_s", False, 0.0, "commanded spin rate about the Sun axis [rad/s] – "
                      "Basilisk: sunSafePoint's omega about sHatBdyCmd", label="Spin rate about the Sun axis"),
        PointingParam("use_css_estimation", False, False,
                      "true: estimate sun heading from this spacecraft's own 'coarse_sun_sensor' "
                      "sensors (cssWlsEst) instead of simpleNav's noise-free truth – requires at "
                      "least one coarse_sun_sensor sensor", label="Estimate Sun heading from CSS"),
    ],
    "locationPointing": [
        # Exactly one of these two (Scenario.validate() enforces the xor).
        # Both are optional rows in the form, and ticking one unticks the
        # other; target_body's fill_on_reset=False keeps "Reset to
        # template" from filling both.
        PointingParam("target_ground_station", False, "<ground station name>",
                      "name of a GroundStationConfig already in this scenario – exactly one of this or "
                      "target_body is required", label="Point at ground station"),
        PointingParam("target_body", False, "moon",
                      "name of a SPICE-tracked body (gravity.central_body or a gravity"
                      ".third_body_perturbers entry) to point at directly – exactly one of this or "
                      "target_ground_station is required", fill_on_reset=False, label="Point at celestial body"),
        PointingParam("pHat_B", False, [0.0, 0.0, 1.0], "body-frame pointing axis, unit vector [-]",
                      label="Pointing axis"),
    ],
    "attitudeTimeline": [],  # its entries are attitude_timeline, edited in gui.attitude_timeline_editor
    # Schema 19 (engine.attitude_modes): every key optional, its default the example.
    "spinStabilised": [
        PointingParam("spin_axis_b", False, [0.0, 0.0, 1.0], "body axis the spacecraft spins about, unit vector "
                      "[-] – best the axis of largest inertia", label="Spin axis"),
        PointingParam("spin_rate_rpm", False, 5.0, "spin rate held about the spin axis [rpm]", label="Spin rate"),
        PointingParam("point_spin_axis_at_sun", False, False, "true: turn the spin axis toward the Sun instead of "
                      "the inertial target", label="Point the spin axis at the Sun"),
        PointingParam("spin_axis_target_n", False, [0.0, 0.0, 1.0], "inertial direction for the spin axis, unit "
                      "vector [-]", label="Spin axis target (inertial)"),
        PointingParam("precession_time_constant_s", False, 600.0, "time constant of turning the spin axis [s]",
                      label="Precession time constant"),
        PointingParam("nutation_time_constant_s", False, 60.0, "time constant of nutation damping [s]",
                      label="Nutation damping time constant"),
        PointingParam("spin_rate_time_constant_s", False, 300.0, "time constant of the spin rate control [s]",
                      label="Spin rate time constant"),
        PointingParam("max_torque_nm", False, 0.0, "largest commanded torque [N*m] – 0: no limit",
                      label="Max torque"),
    ],
    "momentumBias": [
        PointingParam("nadir_axis_b", False, [0.0, 0.0, 1.0], "body axis kept toward the central body, unit "
                      "vector [-] – at right angles to the bias wheel's axis", label="Nadir axis"),
        PointingParam("pitch_time_constant_s", False, 60.0, "time constant of the wheel's pitch control [s]",
                      label="Pitch time constant"),
        PointingParam("roll_yaw_time_constant_s", False, 600.0, "time constant of the torque rods' roll and yaw "
                      "control [s]", label="Roll/yaw time constant"),
        PointingParam("nutation_time_constant_s", False, 120.0, "time constant of the torque rods' nutation damping "
                      "[s]", label="Nutation damping time constant"),
        PointingParam("wheel_speed_time_constant_s", False, 3000.0, "time constant of the torque rods' hold on the "
                      "wheel's bias speed [s]", label="Wheel speed hold time constant"),
    ],
}

# One line per mode, shown under the mode combo.
MODE_SUMMARIES: dict = {
    None: "No attitude control: the spacecraft coasts under the torques that are switched on.",
    "inertial3D": "Holds one fixed attitude relative to the stars.",
    "hillPoint": "Keeps the body aligned with the orbit (Hill) frame: radial, along-track, orbit normal.",
    "velocityPoint": "Keeps the body aligned with the velocity direction.",
    "sunSafePoint": "Points a body axis at the Sun.",
    "locationPointing": "Points a body axis at a ground station or a celestial body.",
    "attitudeTimeline": "Follows a list of pointing entries, each started at a time or by an event "
                        "(eclipse, a pass, periapsis, apoapsis).",
    "spinStabilised": "Spins about one axis and turns that axis toward a target, with thrusters or an ideal torque.",
    "momentumBias": "Holds nadir with one biased wheel for pitch; torque rods, if fitted, steady roll and yaw.",
}

TARGET_BODIES = ["moon", "sun", "earth", "mars barycenter", "venus", "jupiter barycenter"]

# K and P show the reference gains here; the editor replaces an unticked
# one with the gain the engine applies, scaled to the spacecraft's inertia
# (engine.control_gains, which needs no Basilisk; _show_default_gains).
GAIN_PARAMS: list[PointingParam] = [
    # The units are those of mrpFeedback's control law, L_r = -K sigma - [P] delta_omega - [P][K_I] z
    # (Basilisk's mrpFeedback.rst; sigma is dimensionless, z is in N*m*s): its header's comments give K as
    # [rad/sec], Ki and integralLimit as [N*m], which the law does not bear out (docs/models/
    # flight-software-and-navigation.md, "The attitude controller's gains").
    PointingParam("K", False, control_gains.DEFAULT_MRP_GAINS["K"],
                  "MRP feedback proportional (attitude) gain [N*m] – unticked, the reference 3.5 scaled to the "
                  "spacecraft's inertia", label="Attitude gain K"),
    PointingParam("P", False, control_gains.DEFAULT_MRP_GAINS["P"],
                  "MRP feedback derivative (rate) gain [N*m*s] – unticked, the reference 30 scaled to the "
                  "spacecraft's inertia", label="Rate gain P"),
    PointingParam("Ki", False, -1.0, "integral gain [1/(N*m*s^2)] – negative disables integral feedback",
                  label="Integral gain Ki"),
    PointingParam("integral_limit", False, 0.0,
                  "integral windup limit [s] – the largest each element of the integral of sigma may reach",
                  label="Integral limit"),
]


# The modes in the FSW mode field: the single-target modes, then the attitude timeline, which
# combines them, then target pointing with its own target fields (as SUPPORTED_FSW_MODES, but the
# timeline before locationPointing).
MODE_ORDER = [m for m in SUPPORTED_FSW_MODES
                   if m not in ("attitudeTimeline", "locationPointing", "spinStabilised", "momentumBias")] + [
    "attitudeTimeline", "locationPointing", "spinStabilised", "momentumBias"]


def template_params(fsw_mode: str | None) -> dict:
    if fsw_mode is None:
        return {}
    return {spec.key: spec.example for spec in MODE_PARAMS.get(fsw_mode, []) if spec.fill_on_reset}


def missing_required_keys(fsw_mode: str | None, params: dict) -> list[str]:
    if fsw_mode is None:
        return []
    if fsw_mode == "locationPointing":
        # Exactly one of these two satisfies locationPointing's own
        # requirement (Scenario.validate() enforces the xor itself, with a
        # specific error message, if both end up present).
        return [] if ("target_ground_station" in params or "target_body" in params) else ["target_ground_station"]
    return [spec.key for spec in MODE_PARAMS.get(fsw_mode, []) if spec.required and spec.key not in params]


def hint_text(fsw_mode: str | None) -> str:
    return MODE_SUMMARIES.get(fsw_mode, "")
