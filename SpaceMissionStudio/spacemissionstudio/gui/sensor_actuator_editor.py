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

"""One reusable list-editor widget for :class:`schema.scenario.SensorConfig`
and :class:`schema.scenario.ActuatorConfig` -- their shape is identical
(``kind``, ``name``, ``params``), so one generic widget covers both,
parameterized by which item class and which kind whitelist to use.

``params`` is edited through :class:`gui.param_form.ParamForm`: one
labelled row per parameter known to _KIND_PARAM_SPECS (unit in the field,
full description in the tooltip, a checkbox on each optional parameter).
The schema keeps ``params`` an open dict (see
``schema.scenario.SensorConfig``'s docstring): any other key stays as it
is, and the form names it (decision NJ-1). Real user feedback replaced the earlier layout (a
cramped bullet-list reference over a JSON box, and the device information
as raw text) with this form and a device card.

User feedback (this app's own beginner testing): a blank ``{}`` JSON box
with zero in-dialog guidance meant a user had to already know -- from
reading ``engine/fsw.py``'s source -- which keys a given kind needs, their
units, and which ones are required vs. optional; a missing required key
(e.g. ``coarse_sun_sensor``'s ``nHat_B``) wasn't caught here either, only
much later when the OUTER spacecraft-editor dialog's
``SpacecraftConfig.validate()`` ran, decontextualized from the params box
that actually needs fixing. Fixed by _KIND_PARAM_SPECS below, which drives:
a per-kind help label, a "Reset to template" button that fills the params
box with a working example for the selected kind, and an immediate
required-key check right in this dialog. Keep _KIND_PARAM_SPECS in sync
with ``engine.fsw.attach_sensors()``/``build_reaction_wheels()``'s actual
``params.get()``/``params[...]`` usage when either changes.

Further user feedback specifically on "placement" of sensors/actuators:
every kind's body-frame direction (``nHat_B``, ``gsHat_B``, ``noise_std_
tesla``'s per-axis triple) used to be a bare 3-element JSON array typed
inside the params box, the one thing about "placement" that actually
affects the simulated physics here (Basilisk's coarseSunSensor/
reactionWheel models care about boresight/spin-axis DIRECTION -- there is
no position/mounting-offset or self-shadowing physics in the specific
Basilisk modules this app wires up, so a position field for these would be
cosmetic, not physical; :class:`schema.scenario.PowerConfig`'s
``panel_normal_b`` already got its own X/Y/Z spin boxes in
``gui.spacecraft_editor`` since Phase 1 -- see that dialog -- sensors/
actuators just hadn't caught up). Fixed: any 3-element-list-valued spec in
_KIND_PARAM_SPECS now gets its own X/Y/Z spin-box row (with a Normalize
button, since these are meant to be unit vectors and Basilisk does not
renormalize them), separate from the JSON box, which now only holds the
kind's non-vector keys.
"""

from __future__ import annotations

import copy
import dataclasses

import html
import re
from typing import NamedTuple

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QBoxLayout,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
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

from ..engine.device_catalog import catalog_entries_for_kind
from ..schema.scenario import RW_TYPES, THRUSTER_TYPES
from .field_text import kind_label
from .feedback import clear_invalid, mark_invalid, show_dialog_error, show_toast
from .field_paths import tag
from .inline_form import InlineForm
from .param_form import ParamForm
from .theme import SPACE, on_change, set_role
from .theme.richtext import css, status_css
from .widgets import ComboBox


# Optional parameters a new device starts with all the same: without them a new device of the kind
# does not validate (FA-25: a reaction wheel added with Add had no u_max, Js or Omega_max, and the
# spacecraft could not be applied until they were typed). A custom wheel takes Js, or the
# Omega_max + maxMomentum pair, never both: the starting point gives Js and Omega_max only.
_STARTER_KEYS = {"reaction_wheel": ("Omega_max", "u_max", "Js")}


class _ParamSpec(NamedTuple):
    key: str
    required: bool
    example: object
    help_text: str  # includes units, where the quantity has physical meaning
    # True for a direction (nHat_B, gsHat_B, tHat_B, ...), where "Normalize"
    # (rescale to unit length, preserving direction) is a meaningful, safe
    # action. False for a 3-element vector that ISN'T a direction -- a
    # position like thruster r_B [m], or a per-axis quantity like
    # magnetometer noise_std_tesla [T] -- where clicking Normalize would
    # silently corrupt the value (e.g. rescale a thruster's location to
    # exactly 1 meter from the body origin). Found while adding "thruster"
    # below: r_B needed its own vector row (same X/Y/Z treatment as every
    # other 3-element param) but must NOT offer Normalize, which this
    # module previously offered unconditionally on every 3-element spec --
    # also fixes the same latent bug already present on magnetometer's
    # noise_std_tesla.
    normalizable: bool = True
    label: str = ""  # short form-row label; filled from _PARAM_LABELS below

    @property
    def is_vector(self) -> bool:
        return isinstance(self.example, list) and len(self.example) == 3


# One entry per SUPPORTED_SENSOR_KINDS/SUPPORTED_ACTUATOR_KINDS value that
# engine.fsw actually builds.
_KIND_PARAM_SPECS: dict[str, list[_ParamSpec]] = {
    "star_tracker": [
        _ParamSpec("noise_arcsec", False, 0.0, "1-sigma attitude noise [arcsec]"),
        # Device-interface realism (real user feedback: "the user should
        # be able to... select from a range of commonly used devices...
        # with faults/saturation/encoders"). All real, Basilisk-native
        # StarTracker/ImuSensor/CoarseSunSensor/Magnetometer fields
        # (StarTracker.walkBounds, ImuSensor.senRotBias/senTransBias/
        # senRotMax/senTransMax/setLSBs, CoarseSunSensor.senBias/
        # maxOutput/minOutput/faultState, Magnetometer.senBias/
        # maxOutput/minOutput/setFaultState/stuckValue/spikeProbability/
        # spikeAmount) -- applied automatically by Basilisk's own
        # UpdateState() every tick once set, exactly like the
        # noise_arcsec/noise_std/etc. fields above, so there is no
        # separate "enable" flag to also set.
        _ParamSpec("bias_walk_bound_arcsec", False, 0.0, "long-run random-walk BOUND on the noise above "
                    "[arcsec] – 0 (default) means no bounded long-term drift is modeled, only the "
                    "per-tick noise"),
    ],
    "imu": [
        _ParamSpec("gyro_noise_rad_s", False, 0.0, "1-sigma gyro noise [rad/s]"),
        _ParamSpec("accel_noise_m_s2", False, 0.0, "1-sigma accelerometer noise [m/s^2]"),
        _ParamSpec("gyro_bias_rad_s", False, [0.0, 0.0, 0.0], "fixed per-axis gyro bias [rad/s]",
                    normalizable=False),
        _ParamSpec("accel_bias_m_s2", False, [0.0, 0.0, 0.0], "fixed per-axis accelerometer bias [m/s^2]",
                    normalizable=False),
        _ParamSpec("gyro_saturation_rad_s", False, 1000000.0, "gyro output saturation magnitude [rad/s] – "
                    "effectively unbounded by default"),
        _ParamSpec("accel_saturation_m_s2", False, 1000000.0, "accelerometer output saturation magnitude "
                    "[m/s^2] – effectively unbounded by default"),
        _ParamSpec("gyro_lsb_rad_s", False, 0.0, "gyro encoder/ADC quantization step size [rad/s] – 0 "
                    "(default) means effectively continuous, no quantization"),
        _ParamSpec("accel_lsb_m_s2", False, 0.0, "accelerometer encoder/ADC quantization step size "
                    "[m/s^2] – 0 (default) means effectively continuous, no quantization"),
    ],
    "coarse_sun_sensor": [
        _ParamSpec("nHat_B", True, [1.0, 0.0, 0.0], "sensor boresight direction, body frame, unit vector [-]"),
        _ParamSpec("fov_deg", False, 90.0, "full field of view [deg]"),
        _ParamSpec("noise_std", False, 0.0, "1-sigma output noise (cosine-law output units) [-]"),
        _ParamSpec("bias", False, 0.0, "fixed sensor bias (cosine-law output units) [-]"),
        _ParamSpec("saturation_max", False, 1000000.0, "output saturation upper bound (cosine-law output "
                    "units) [-] – effectively unbounded by default"),
        _ParamSpec("saturation_min", False, 0.0, "output saturation lower bound (cosine-law output "
                    "units) [-]"),
        _ParamSpec("fault_mode", False, "none", "hardware fault to simulate: 'none' / 'stuck_current' "
                    "(freezes at the last real reading) / 'stuck_max' (freezes at saturation_max) / "
                    "'stuck_rand' (freezes at one random value for the whole run) / 'random' (every "
                    "sample replaced with fresh noise of fault_noise_std)"),
        _ParamSpec("fault_noise_std", False, 0.0, "noise std dev used only when fault_mode='random' [-]"),
    ],
    "magnetometer": [
        _ParamSpec("noise_std_tesla", False, [0.0, 0.0, 0.0], "1-sigma noise per body axis [T]",
                    normalizable=False),
        _ParamSpec("bias_tesla", False, [0.0, 0.0, 0.0], "fixed per-axis bias [T]", normalizable=False),
        _ParamSpec("saturation_tesla", False, 1000000.0, "symmetric output saturation magnitude [T] "
                    "(clips at +/- this value) – effectively unbounded by default"),
        _ParamSpec("fault_mode", False, "none", "hardware fault to simulate on fault_axis below: 'none' "
                    "/ 'stuck_current' (freezes at the last real reading) / 'stuck_value' (freezes at "
                    "stuck_value_tesla) / 'spiking' (randomly multiplies the true reading by "
                    "spike_amount with probability spike_probability each tick)"),
        _ParamSpec("fault_axis", False, 0, "which body axis (0/1/2) the fault mode above applies to – a "
                    "real single-axis sensor-element failure does not take out the other two axes"),
        _ParamSpec("stuck_value_tesla", False, 0.0, "value fault_axis freezes at when fault_mode="
                    "'stuck_value' [T]"),
        _ParamSpec("spike_probability", False, 0.1, "per-tick probability of a spike when fault_mode="
                    "'spiking' [-]"),
        _ParamSpec("spike_amount", False, 2.0, "multiplier applied to the true reading on a spike when "
                    "fault_mode='spiking' [-]"),
    ],
    # Schema 18 (42 review I42-07, engine.sensor_models): a GNSS receiver and a fine sun sensor (SMS modules),
    # and an accelerometer (Basilisk's imuSensor, its accelerometer only).
    "gnss_receiver": [
        _ParamSpec("position_noise_m", False, 0.0, "1-sigma position noise per axis [m]"),
        _ParamSpec("velocity_noise_m_s", False, 0.0, "1-sigma velocity noise per axis [m/s]"),
        _ParamSpec("update_interval_s", False, 1.0, "time between fixes [s] – the fix is held in between; 1 s "
                    "(1 Hz) by default"),
        _ParamSpec("max_altitude_km", False, 3000.0, "highest altitude with a fix [km] – a receiver made for low "
                    "orbits loses the GNSS satellites above it; unset: no limit"),
        _ParamSpec("nHat_B", False, [0.0, 0.0, -1.0], "antenna direction, body frame, unit vector [-] – unset: "
                    "the antenna always sees the GNSS satellites"),
        _ParamSpec("max_zenith_angle_deg", False, 90.0, "largest angle between the antenna and the local zenith "
                    "with a fix [deg] – beyond it the Earth is between the antenna and the GNSS satellites"),
    ],
    "fine_sun_sensor": [
        _ParamSpec("nHat_B", True, [1.0, 0.0, 0.0], "sensor boresight direction, body frame, unit vector [-]"),
        _ParamSpec("x_axis_B", False, [0.0, 1.0, 0.0], "sensor first (alpha) axis, body frame [-] – made "
                    "perpendicular to the boresight; unset: the body axis least along the boresight"),
        _ParamSpec("fov_deg", False, 120.0, "full field of view [deg] – no reading outside it"),
        _ParamSpec("noise_arcsec", False, 0.0, "1-sigma noise on each of the two angles [arcsec]"),
        _ParamSpec("lsb_arcsec", False, 0.0, "quantization step of the angles [arcsec] – 0 (default) means "
                    "effectively continuous"),
    ],
    "accelerometer": [
        _ParamSpec("noise_m_s2", False, 0.0, "1-sigma noise per axis [m/s^2]"),
        _ParamSpec("bias_m_s2", False, [0.0, 0.0, 0.0], "fixed per-axis bias [m/s^2]", normalizable=False),
        _ParamSpec("saturation_m_s2", False, 1000000.0, "output saturation magnitude [m/s^2] – effectively "
                    "unbounded by default"),
        _ParamSpec("lsb_m_s2", False, 0.0, "quantization step [m/s^2] – 0 (default) means effectively "
                    "continuous"),
    ],
    "reaction_wheel": [
        _ParamSpec("gsHat_B", True, [0.0, 0.0, 1.0], "spin-axis direction, body frame, unit vector [-]"),
        _ParamSpec("rw_type", False, "custom",
                    "wheel model name known to Basilisk's simIncludeRW.rwFactory(), e.g. 'Honeywell_HR12' "
                    "(which needs maxMomentum 12, 25 or 50 N·m·s)"),
        _ParamSpec("Omega_max", False, 6000.0, "max wheel speed [RPM]"),
        _ParamSpec("u_max", False, 0.2, "max motor torque [N*m]"),
        _ParamSpec("Js", False, 0.028, "wheel inertia about the spin axis [kg*m^2] – rw_type='custom' can "
                    "derive this from maxMomentum [N*m*s] instead, but NOT both: rwFactory.create() hard"
                    "-exits the whole process if Js and maxMomentum are both set"),
        # Template recreatability (TR-01): 19 templates set maxMomentum and template 12 sets the
        # starting speed Omega; both were reachable only as JSON in the Advanced box.
        _ParamSpec("maxMomentum", False, 6.0, "momentum capacity [N*m*s] – a named rw_type needs one of its "
                    "listed values (Honeywell_HR12: 12, 25 or 50); rw_type='custom' derives Js from it as "
                    "maxMomentum / Omega_max, so set it OR Js, never both"),
        _ParamSpec("Omega", False, 0.0, "wheel speed at the start [RPM] – 0 (default) starts the wheel at rest"),
        # Until 2.37 only the JSON box took it (decision NJ-3).
        _ParamSpec("rWB_B", False, [0.0, 0.0, 0.0], "wheel location, body frame [m] – for the jitter of its "
                    "imbalance; unset: the body origin", normalizable=False),
        # Wheel imbalance (review I42-06, decision WJ-1): engine.fsw sets them on the wheel after
        # rwFactory.create(); a named rw_type gives its own when they are unset. The pointing budget's Add Wheel
        # Jitter turns them into jitter; the run uses them only with RWModel JitterSimple.
        _ParamSpec("U_s", False, 0.0, "static imbalance [kg*m] – the rotor's mass times its centre's offset "
                    "from the spin axis; unset: the wheel model's own (0 for 'custom')"),
        _ParamSpec("U_d", False, 0.0, "dynamic imbalance [kg*m^2] – the rotor's product of inertia about the "
                    "spin axis; unset: the wheel model's own (0 for 'custom')"),
        # Rotor modes (second-pass review I42-38, decision WJ-11): for the jitter estimate only; no Basilisk
        # wheel takes them. A mode needs its damping, the rocking mode also the inertia ratio.
        _ParamSpec("radial_mode_hz", False, 100.0, "the rotor's radial (sideways) mode on a stiff mount [Hz] – "
                    "raises the static imbalance's force near it; needs the radial damping; unset: none"),
        _ParamSpec("radial_damping", False, 0.02, "damping ratio of the radial mode, between 0 and 1 [-]"),
        _ParamSpec("rocking_mode_hz", False, 100.0, "the rotor's rocking (tilt) mode at rest on a stiff mount [Hz] "
                    "– raises the dynamic imbalance's torque near it; needs the rocking damping and the inertia "
                    "ratio; unset: none"),
        _ParamSpec("rocking_damping", False, 0.02, "damping ratio of the rocking mode, between 0 and 1 [-]"),
        _ParamSpec("rotor_inertia_ratio", False, 1.5, "the rotor's inertia about its spin axis over its inertia "
                    "across it, I_p / I_t, more than 0 and at most 2 [-]"),
        # Device-interface realism: real simIncludeRW.rwFactory() kwargs,
        # already passed straight through by this app's own
        # engine.fsw._coerce_rw_kwargs() -- these were already wired, just
        # not previously surfaced here for discovery.
        _ParamSpec("useRWfriction", False, False, "enable the internal wheel friction model below – off "
                    "by default, matching simIncludeRW's own default"),
        _ParamSpec("fCoulomb", False, 0.0, "Coulomb (constant-magnitude) friction torque [N*m] – only "
                    "applied when useRWfriction is true"),
        _ParamSpec("fStatic", False, 0.0, "static friction torque magnitude [N*m] – only applied when "
                    "useRWfriction is true"),
        _ParamSpec("cViscous", False, 0.0, "viscous friction coefficient [N*m*s/rad] – only applied "
                    "when useRWfriction is true"),
        _ParamSpec("betaStatic", False, -1.0, "Stribeck friction coefficient [-] – positive enables "
                    "Stribeck friction, negative (default) disables it; only relevant when "
                    "useRWfriction is true"),
        # Thermal simulation: an OPTIONAL motor-thermal model
        # (motorThermal.MotorThermal) -- an all-or-nothing group (see
        # schema.scenario.SpacecraftConfig.validate()'s own
        # motor_thermal_* check): set NONE of these four for no thermal
        # model on this wheel (the default, and the common case), or ALL
        # four together to add one. motor_thermal_ambient_temp_c has a real
        # 0 C Basilisk-side default and is independently optional even
        # within this group (its own row since TR-01: template 20 sets it).
        _ParamSpec("motor_thermal_initial_temp_c", False, 20.0, "starting motor temperature [C] – set this "
                    "(together with the other three motor_thermal_* fields below) to enable a motor-thermal "
                    "model for this wheel; leave all four unset for none"),
        _ParamSpec("motor_thermal_efficiency", False, 0.7, "mechanical efficiency [-], strictly between 0 "
                    "and 1 – motorThermal.MotorThermal rejects 1.0 itself (modeled as a real inefficiency), "
                    "not just values above it"),
        _ParamSpec("motor_thermal_ambient_resistance_w_c", False, 5.0, "thermal resistance to the "
                    "surrounding environment [C/W] – lower means heat dissipates faster"),
        _ParamSpec("motor_thermal_heat_capacity_j_c", False, 50.0, "motor heat capacity [J/C] – "
                    "mass * specific heat, e.g. a steel motor's specific heat is about 466 J/kg/C"),
        _ParamSpec("motor_thermal_ambient_temp_c", False, 20.0, "temperature around the motor [C] – 0 C "
                    "(Basilisk's default) when unset; only used with the four motor_thermal_* fields above"),
    ],
    "thruster": [
        _ParamSpec("r_B", True, [1.0, 0.0, 0.0], "thruster location, body frame [m]", normalizable=False),
        _ParamSpec("tHat_B", True, [1.0, 0.0, 0.0], "thrust direction, body frame, unit vector [-]"),
        _ParamSpec("MaxThrust", True, 1.0, "maximum thrust [N]"),
        _ParamSpec("thruster_type", False, "Blank_Thruster",
                    "thruster model name known to Basilisk's simIncludeThruster.thrusterFactory(), "
                    "e.g. 'MOOG_Monarc_1' – 'Blank_Thruster' means no type-specific defaults, use the "
                    "params here as-is"),
        _ParamSpec("steadyIsp", False, 220.0, "fuel efficiency [s]"),
        _ParamSpec("MinOnTime", False, 0.020, "minimum on time [s] – the run applies it only with 'Apply the minimum "
                    "on-time' below"),
        # thrusterFactory.create() puts MinOnTime back to 0 without this switch (decision NJ-3).
        _ParamSpec("useMinPulseTime", False, False, "the run applies the minimum on-time: the one above, or else the "
                    "one of the thruster model – off by default, as in Basilisk"),
        # Device-interface realism: a real simIncludeThruster.thrusterFactory()
        # kwarg, already passed straight through by this app's own
        # engine.fsw._coerce_thruster_kwargs() -- already wired, just not
        # previously surfaced here for discovery.
        _ParamSpec("thrusterMagDisp", False, 0.0, "thrust-magnitude manufacturing/performance dispersion, "
                    "applied once at build time [%]"),
    ],
    "magnetic_torque_rod": [
        _ParamSpec("gtHat_B", True, [1.0, 0.0, 0.0], "dipole-axis direction, body frame, unit vector [-]"),
        _ParamSpec("max_dipole_a_m2", True, 0.1, "maximum commandable dipole magnitude [A*m^2]"),
    ],
    # Schema 19 (engine.cmg): Basilisk's vscmgStateEffector with velocity steering.
    "control_moment_gyro": [
        _ParamSpec("gimbal_axis_b", True, [0.8165, 0.0, 0.5774], "gimbal axis, body frame, unit vector [-]"),
        _ParamSpec("spin_axis_b", True, [0.0, 1.0, 0.0], "wheel spin axis at gimbal angle 0, body frame, unit "
                    "vector [-] – at right angles to the gimbal axis"),
        _ParamSpec("wheel_inertia_kg_m2", True, 0.024, "wheel inertia about its spin axis [kg*m^2]"),
        _ParamSpec("gimbal_inertia_kg_m2", True, 0.02, "gimbal inertia about its axis [kg*m^2]"),
        _ParamSpec("wheel_speed_rpm", True, 6000.0, "nominal wheel speed [rpm]"),
        _ParamSpec("mass_kg", False, 18.4, "mass of wheel and gimbal [kg]"),
        _ParamSpec("max_gimbal_rate_deg_s", False, 0.0, "largest gimbal rate [deg/s] – 0: no limit"),
        _ParamSpec("initial_gimbal_angle_deg", False, 0.0, "gimbal angle at the start [deg]"),
        _ParamSpec("position_b", False, [0.0, 0.0, 0.0], "position, body frame [m]", normalizable=False),
    ],
    # Thermal simulation: models the temperature of ANY flat-plate
    # component (not a specific physical device the way the other kinds
    # above are -- see SUPPORTED_SENSOR_KINDS's own comment), via
    # sensorThermal.SensorThermal, chained into an optional
    # tempMeasurement.TempMeasurement measurement-noise/fault layer below
    # (same device-interface-realism shape as every other sensor kind).
    "thermal": [
        _ParamSpec("nHat_B", True, [0.0, 0.0, 1.0], "face-normal direction, body frame, unit vector [-]"),
        _ParamSpec("area_m2", True, 1.0, "radiative surface area [m^2]"),
        _ParamSpec("absorptivity", True, 0.25, "absorptivity coefficient (0, 1] [-]"),
        _ParamSpec("emissivity", True, 0.34, "emissivity coefficient (0, 1] [-]"),
        _ParamSpec("mass_kg", False, 2.0, "mass [kg] – defaults to 1 kg if unset"),
        _ParamSpec("specific_heat_j_kg_k", False, 890.0, "specific heat [J/kg/K] – defaults to 890 "
                    "(aluminum) if unset"),
        _ParamSpec("initial_temp_c", False, 0.0, "starting temperature [C] – defaults to 30 C if unset"),
        _ParamSpec("power_draw_w", False, 0.0, "internal power dissipated as heat [W] – 0 (default) means "
                    "none"),
        _ParamSpec("measurement_bias_c", False, 0.0, "fixed measurement bias, always added [C] – 0 "
                    "(default) means none"),
        _ParamSpec("measurement_noise_std_c", False, 0.0, "1-sigma measurement noise [C] – 0 (default) "
                    "means none"),
        _ParamSpec("measurement_walk_bound_c", False, 0.0, "long-run random-walk BOUND on the noise above "
                    "[C] – 0 (default) means no bounded long-term drift is modeled"),
        _ParamSpec("measurement_fault_mode", False, "none", "hardware fault to simulate: 'none' / "
                    "'stuck_current' (freezes at the last real reading) / 'stuck_value' (freezes at "
                    "measurement_stuck_value_c) / 'spiking' (randomly multiplies the reading by "
                    "measurement_spike_amount with probability measurement_spike_probability each tick)"),
        _ParamSpec("measurement_stuck_value_c", False, 0.0, "value measurement_fault_mode='stuck_value' "
                    "freezes at [C]"),
        _ParamSpec("measurement_spike_probability", False, 0.1, "per-tick probability of a spike when "
                    "measurement_fault_mode='spiking' [-]"),
        _ParamSpec("measurement_spike_amount", False, 2.0, "multiplier applied to the reading on a spike "
                    "when measurement_fault_mode='spiking' [-]"),
    ],
}

# Short form-row labels (the full description stays in each row's
# tooltip). Keyed by (kind, key) so the same key can read differently per
# kind; a missing entry falls back to the start of the help text.
_PARAM_LABELS: dict[tuple[str, str], str] = {
    ("star_tracker", "noise_arcsec"): "Attitude noise (1-sigma)",
    ("star_tracker", "bias_walk_bound_arcsec"): "Bias random-walk bound",
    ("imu", "gyro_noise_rad_s"): "Gyro noise (1-sigma)",
    ("imu", "accel_noise_m_s2"): "Accel. noise (1-sigma)",
    ("imu", "gyro_bias_rad_s"): "Gyro bias",
    ("imu", "accel_bias_m_s2"): "Accel. bias",
    ("imu", "gyro_saturation_rad_s"): "Gyro saturation",
    ("imu", "accel_saturation_m_s2"): "Accel. saturation",
    ("imu", "gyro_lsb_rad_s"): "Gyro quantization step",
    ("imu", "accel_lsb_m_s2"): "Accel. quantization step",
    ("coarse_sun_sensor", "nHat_B"): "Boresight direction",
    ("coarse_sun_sensor", "fov_deg"): "Field of view (full)",
    ("coarse_sun_sensor", "noise_std"): "Output noise (1-sigma)",
    ("coarse_sun_sensor", "bias"): "Output bias",
    ("coarse_sun_sensor", "saturation_max"): "Saturation, upper",
    ("coarse_sun_sensor", "saturation_min"): "Saturation, lower",
    ("coarse_sun_sensor", "fault_mode"): "Fault mode",
    ("coarse_sun_sensor", "fault_noise_std"): "Fault noise (random mode)",
    ("magnetometer", "noise_std_tesla"): "Noise per axis (1-sigma)",
    ("magnetometer", "bias_tesla"): "Bias per axis",
    ("magnetometer", "saturation_tesla"): "Saturation",
    ("magnetometer", "fault_mode"): "Fault mode",
    ("magnetometer", "fault_axis"): "Fault axis (0, 1 or 2)",
    ("magnetometer", "stuck_value_tesla"): "Stuck value",
    ("magnetometer", "spike_probability"): "Spike probability per tick",
    ("magnetometer", "spike_amount"): "Spike multiplier",
    ("gnss_receiver", "position_noise_m"): "Position noise (1-sigma)",
    ("gnss_receiver", "velocity_noise_m_s"): "Velocity noise (1-sigma)",
    ("gnss_receiver", "update_interval_s"): "Time between fixes",
    ("gnss_receiver", "max_altitude_km"): "Highest altitude with a fix",
    ("gnss_receiver", "nHat_B"): "Antenna direction",
    ("gnss_receiver", "max_zenith_angle_deg"): "Largest antenna zenith angle",
    ("fine_sun_sensor", "nHat_B"): "Boresight",
    ("fine_sun_sensor", "x_axis_B"): "First axis (alpha)",
    ("fine_sun_sensor", "fov_deg"): "Field of view (full cone)",
    ("fine_sun_sensor", "noise_arcsec"): "Angle noise (1-sigma)",
    ("fine_sun_sensor", "lsb_arcsec"): "Angle quantization step",
    ("accelerometer", "noise_m_s2"): "Noise (1-sigma)",
    ("accelerometer", "bias_m_s2"): "Bias per axis",
    ("accelerometer", "saturation_m_s2"): "Saturation",
    ("accelerometer", "lsb_m_s2"): "Quantization step",
    ("reaction_wheel", "gsHat_B"): "Spin axis",
    ("reaction_wheel", "rw_type"): "Wheel model",
    ("reaction_wheel", "Omega_max"): "Max wheel speed",
    ("reaction_wheel", "u_max"): "Max motor torque",
    ("reaction_wheel", "Js"): "Rotor inertia (spin axis)",
    ("reaction_wheel", "maxMomentum"): "Momentum capacity",
    ("reaction_wheel", "Omega"): "Start wheel speed",
    ("reaction_wheel", "rWB_B"): "Location",
    ("reaction_wheel", "U_s"): "Static imbalance",
    ("reaction_wheel", "U_d"): "Dynamic imbalance",
    ("reaction_wheel", "radial_mode_hz"): "Rotor radial mode",
    ("reaction_wheel", "radial_damping"): "Radial mode damping",
    ("reaction_wheel", "rocking_mode_hz"): "Rotor rocking mode",
    ("reaction_wheel", "rocking_damping"): "Rocking mode damping",
    ("reaction_wheel", "rotor_inertia_ratio"): "Rotor inertia ratio",
    ("reaction_wheel", "motor_thermal_ambient_temp_c"): "Motor surroundings temperature",
    ("reaction_wheel", "useRWfriction"): "Friction model",
    ("reaction_wheel", "fCoulomb"): "Coulomb friction",
    ("reaction_wheel", "fStatic"): "Static friction",
    ("reaction_wheel", "cViscous"): "Viscous friction",
    ("reaction_wheel", "betaStatic"): "Stribeck coefficient",
    ("reaction_wheel", "motor_thermal_initial_temp_c"): "Motor start temperature",
    ("reaction_wheel", "motor_thermal_efficiency"): "Motor efficiency",
    ("reaction_wheel", "motor_thermal_ambient_resistance_w_c"): "Motor thermal resistance",
    ("reaction_wheel", "motor_thermal_heat_capacity_j_c"): "Motor heat capacity",
    ("thruster", "r_B"): "Location",
    ("thruster", "tHat_B"): "Thrust direction",
    ("thruster", "MaxThrust"): "Max thrust",
    ("thruster", "thruster_type"): "Thruster model",
    ("thruster", "steadyIsp"): "Specific impulse",
    ("thruster", "MinOnTime"): "Minimum on-time",
    ("thruster", "useMinPulseTime"): "Apply the minimum on-time",
    ("thruster", "thrusterMagDisp"): "Thrust dispersion",
    ("magnetic_torque_rod", "gtHat_B"): "Dipole axis",
    ("magnetic_torque_rod", "max_dipole_a_m2"): "Max dipole",
    ("control_moment_gyro", "gimbal_axis_b"): "Gimbal axis",
    ("control_moment_gyro", "spin_axis_b"): "Spin axis at gimbal 0",
    ("control_moment_gyro", "wheel_inertia_kg_m2"): "Wheel inertia (spin axis)",
    ("control_moment_gyro", "gimbal_inertia_kg_m2"): "Gimbal inertia",
    ("control_moment_gyro", "wheel_speed_rpm"): "Wheel speed",
    ("control_moment_gyro", "mass_kg"): "Mass",
    ("control_moment_gyro", "max_gimbal_rate_deg_s"): "Max gimbal rate",
    ("control_moment_gyro", "initial_gimbal_angle_deg"): "Start gimbal angle",
    ("control_moment_gyro", "position_b"): "Position",
    ("thermal", "nHat_B"): "Face normal",
    ("thermal", "area_m2"): "Radiating area",
    ("thermal", "absorptivity"): "Absorptivity (0-1)",
    ("thermal", "emissivity"): "Emissivity (0-1)",
    ("thermal", "mass_kg"): "Mass",
    ("thermal", "specific_heat_j_kg_k"): "Specific heat",
    ("thermal", "initial_temp_c"): "Start temperature",
    ("thermal", "power_draw_w"): "Internal heat",
    ("thermal", "measurement_bias_c"): "Sensor bias",
    ("thermal", "measurement_noise_std_c"): "Sensor noise (1-sigma)",
    ("thermal", "measurement_walk_bound_c"): "Sensor bias-walk bound",
    ("thermal", "measurement_fault_mode"): "Sensor fault mode",
    ("thermal", "measurement_stuck_value_c"): "Sensor stuck value",
    ("thermal", "measurement_spike_probability"): "Spike probability per tick",
    ("thermal", "measurement_spike_amount"): "Spike multiplier",
}
_KIND_PARAM_SPECS = {
    kind: [spec._replace(label=_PARAM_LABELS.get((kind, spec.key), "")) for spec in specs]
    for kind, specs in _KIND_PARAM_SPECS.items()
}

# Schema-valid (SUPPORTED_ACTUATOR_KINDS) but engine.fsw/engine.service
# raise a specific error if actually configured -- see
# schema.scenario.SUPPORTED_ACTUATOR_KINDS's module-level docstring note.
# Selectable here (so a saved scenario file using one can still be
# opened/edited), but flagged with an in-dialog warning rather than
# letting a beginner discover this only when Run Simulation fails. Empty
# now -- every SUPPORTED_ACTUATOR_KINDS value is wired up by engine.fsw
# (see _CONDITIONAL_ACTUATOR_NOTES below for "magnetic_torque_rod"'s own
# extra requirement, which is a condition, not an "unimplemented" gap).
_UNIMPLEMENTED_ACTUATOR_KINDS = ()

# A kind that IS wired up, but only in a specific role with its own extra
# requirement beyond "needs these params" -- shown as an additional note
# above the normal param hint, not a warning that it's unsimulated.
_CONDITIONAL_ACTUATOR_NOTES = {
    "magnetic_torque_rod": (
        "Used to unload reaction wheels (turn on Magnetic momentum management in the Attitude section) or, "
        "with FSW mode Momentum bias, to steady roll and yaw."
    ),
    "control_moment_gyro": (
        "Fit two or more, and no reaction wheels, thrusters or torque rods. They need a short dynamics step "
        "(the run says how short)."
    ),
}


def _missing_required_keys(kind: str, params: dict) -> list[str]:
    return [spec.key for spec in _KIND_PARAM_SPECS.get(kind, []) if spec.required and spec.key not in params]


def _hint_text(kind: str) -> str:
    """Notes/warnings for a kind (shown as a banner only when there are
    any) -- the per-parameter reference itself is now the form's own
    labels, units and tooltips."""
    if kind in _UNIMPLEMENTED_ACTUATOR_KINDS:
        return (
            f"⚠ {kind!r} is schema-valid but not simulated yet – engine.service will raise an error at "
            "Run if this actuator is actually configured on a spacecraft with fsw_mode set. "
            "Pick 'reaction_wheel' for a working actuator."
        )
    note = _CONDITIONAL_ACTUATOR_NOTES.get(kind)
    return f"ℹ {note}" if note else ""


_STATUS_TONES = {"RFI priority": "normal", "RFI": "caution", "Candidate": "off",
                 "Check": "critical", "Development": "caution"}


def _readable_param_names(kind: str, text: str) -> str:
    """``text`` with this kind's parameter keys (``noise_arcsec``) replaced
    by the form's own labels ("Attitude noise (1-sigma)"), so a device
    card reads in the same words as the form beside it."""
    for spec in sorted(_KIND_PARAM_SPECS.get(kind, []), key=lambda s: -len(s.key)):
        if spec.label:
            text = re.sub(rf"(?<![\w.]){re.escape(spec.key)}(?![\w])", spec.label, text)
    return text


def _status_tone(entry) -> str:
    """The tone of a catalog device's procurement status."""
    return next((tone for prefix, tone in _STATUS_TONES.items() if entry.procurement_status.startswith(prefix)), "off")


def _device_card_html(entry) -> str:
    """A catalog device as a structured card: name, summary, labelled facts
    and small-print conversion notes (real user feedback: the old plain-text
    dump looked "unclear, confusing, all over the place and not
    professional")."""
    esc = html.escape
    rows = [
        ("Heritage", esc(entry.heritage)),
        ("Procurement", f"<span style='{status_css(_status_tone(entry))}'>{esc(entry.procurement_status)}</span>"),
        ("Export control", esc(entry.itar_free_note)),
        ("Source", f"<a href='{esc(entry.source_url)}'>{esc(entry.source_url)}</a>"),
    ]
    table = "".join(
        f"<tr><td style='{css('key-cell')}' valign='top'>{label}</td>"
        f"<td style='{css('value-cell')}'>{value}</td></tr>"
        for label, value in rows if value)
    notes = (f"<p style='{css('note')}'>"
             f"<b>How the values were set:</b> {esc(_readable_param_names(entry.kind, entry.notes))}</p>"
             if entry.notes else "")
    return (f"<p style='{css('title')}'>{esc(entry.manufacturer)} {esc(entry.product_name)}</p>"
            f"<p style='{css('meta')}'>{esc(entry.country)}</p>"
            f"<p style='{css('para')}'>{esc(entry.description)}</p>"
            f"<table cellspacing='0'>{table}</table>{notes}")


_NO_MAXIMUM_WIDTH_PX = 16777215  # [px] Qt's QWIDGETSIZE_MAX, which PySide6 does not export


class _ItemEditorDialog(QDialog):
    """Edit one sensor or actuator: Kind and Name, an optional real device
    from the catalog (shown as a card beside the form), and a form with
    one labelled field per parameter of the kind -- units in the field,
    the full description in its tooltip, and a checkbox on each OPTIONAL
    parameter (unchecked = Basilisk's own default). Parameters the form
    doesn't know are kept, and named under the fields (decision NJ-1).

    Real user feedback drove this layout: the old dialog crammed a
    bullet-list parameter reference into a small scroll box, dumped the
    device information as raw text, and took most parameters as raw JSON.
    """

    def __init__(self, item_cls, kind_choices, item=None, parent: QWidget | None = None,
                 other_names: list[str] | None = None):
        super().__init__(parent)
        self._item_cls = item_cls
        self._other_names = other_names or []
        # Per-kind snapshot of the form, so switching Kind away and back
        # never loses an edit (only Reset to template may).
        self._kind_params: dict[str, dict] = {}
        if item is not None:
            self._kind_params[item.kind] = dict(item.params)
        self._item_params = dict(item.params) if item is not None else {}
        # Where it is mounted on the 3D model (model analyses): kept as it is, edited in the scenario file.
        self._mount = copy.deepcopy(getattr(item, "mount", None)) if item is not None else None
        label = "sensor" if item_cls.__name__ == "SensorConfig" else "actuator"
        self.setWindowTitle(f"Edit {label}" if item is not None else f"New {label}")

        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        top = QFormLayout()
        self.kind_combo = ComboBox()
        self.kind_combo.setToolTip("Which kind of hardware this is: it sets the parameters below.")
        for kind in kind_choices:  # its label shown, its code kept (UI-08)
            self.kind_combo.addItem(kind_label(kind), kind)
            self.kind_combo.setItemData(self.kind_combo.count() - 1, kind, Qt.ItemDataRole.ToolTipRole)
        if item is not None:
            index = self.kind_combo.findData(item.kind)
            if index >= 0:
                self.kind_combo.setCurrentIndex(index)
        top.addRow("Kind", self.kind_combo)
        self.name_edit = QLineEdit(item.name if item is not None else "")
        self.name_edit.textChanged.connect(self._on_name_changed)
        top.addRow("Name", self.name_edit)
        layout.addLayout(top)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        set_role(self.hint_label, role="hint")
        layout.addWidget(self.hint_label)

        body = QHBoxLayout()
        body.setSpacing(SPACE["md"])

        # Left: the catalog picker and the selected device's card.
        self._catalog_container = QWidget()
        catalog_layout = QVBoxLayout(self._catalog_container)
        catalog_layout.setContentsMargins(0, 0, 0, 0)
        catalog_title = QLabel("Start from a real device")
        set_role(catalog_title, role="strong")
        catalog_layout.addWidget(catalog_title)
        self.catalog_combo = ComboBox()
        self.catalog_combo.setToolTip("A real, commercially available device for this kind. Its card "
                                      "appears below; Apply fills the parameters with its values.")
        self.catalog_combo.currentIndexChanged.connect(self._on_catalog_selection_changed)
        catalog_layout.addWidget(self.catalog_combo)
        self.apply_catalog_button = QPushButton("Apply device values")
        self.apply_catalog_button.setToolTip("Fill the parameters with the selected device's values "
                                             "(overwrites the current ones).")
        self.apply_catalog_button.clicked.connect(self._on_apply_catalog_entry)
        catalog_layout.addWidget(self.apply_catalog_button)
        self.catalog_info_label = QLabel()
        self.catalog_info_label.setWordWrap(True)
        self.catalog_info_label.setTextFormat(Qt.TextFormat.RichText)
        self.catalog_info_label.setOpenExternalLinks(True)
        on_change(self._restyle)
        self.catalog_info_label.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        self.catalog_info_label.setContentsMargins(SPACE["md"], SPACE["sm"], SPACE["md"], SPACE["sm"])
        card = QFrame()
        card.setObjectName("deviceCard")
        set_role(card, role="card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.addWidget(self.catalog_info_label)
        card_scroll = QScrollArea()
        card_scroll.setWidgetResizable(True)
        card_scroll.setFrameShape(QFrame.Shape.NoFrame)
        card_scroll.setWidget(card)
        self._card_scroll = card_scroll
        self._card, self._catalog_layout = card, catalog_layout
        catalog_layout.addWidget(card_scroll, 1)
        # While no device is picked the card is hidden: this takes the room it
        # leaves, so the choice and its button stay under the heading (VS-10).
        catalog_layout.addStretch(0)
        self._catalog_container.setFixedWidth(340)
        body.addWidget(self._catalog_container)

        # Right: the parameter form.
        params_column = QVBoxLayout()
        params_header = QHBoxLayout()
        params_title = QLabel("Parameters")
        set_role(params_title, role="strong")
        params_header.addWidget(params_title)
        params_header.addStretch(1)
        self.reset_template_button = QPushButton("Reset to template")
        self.reset_template_button.setToolTip("Required parameters back to a working example; optional "
                                              "ones back to their defaults.")
        self.reset_template_button.clicked.connect(self._on_reset_template)
        params_header.addWidget(self.reset_template_button)
        params_column.addLayout(params_header)
        self.params_legend = QLabel("Optional parameters use Basilisk's default unless ticked. Hover a name for "
                                    "details.")
        self.params_legend.setWordWrap(True)
        set_role(self.params_legend, tone="secondary")
        params_column.addWidget(self.params_legend)
        self.param_form = ParamForm(path="params")
        tag(self.kind_combo, "kind")
        tag(self.name_edit, "name")
        form_holder = QWidget()
        holder_layout = QVBoxLayout(form_holder)
        holder_layout.setContentsMargins(SPACE["xs"], SPACE["xs"], SPACE["xs"], SPACE["xs"])
        holder_layout.addWidget(self.param_form)
        holder_layout.addStretch(1)
        form_scroll = QScrollArea()
        form_scroll.setWidgetResizable(True)
        form_scroll.setFrameShape(QFrame.Shape.NoFrame)
        form_scroll.setWidget(form_holder)
        params_column.addWidget(form_scroll, 1)
        self._body, self._params_column, self._form_scroll = body, params_column, form_scroll
        body.addLayout(params_column, 1)
        layout.addLayout(body, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._current_kind = self.kind()
        initial = (dict(item.params) if item is not None
                   else self._default_params(self._current_kind))
        self._build_form(self._current_kind, initial)
        self._rebuild_catalog_row(self._current_kind)
        self._update_hint(self._current_kind)
        self.kind_combo.currentIndexChanged.connect(lambda _index: self._on_kind_changed(self.kind()))
        self.resize(self.sizeHint().expandedTo(QSize(980, 640)))  # [px]

    def embed_in_page(self) -> None:
        """Shown under the device list (UI overhaul M4b), in a page that
        scrolls itself: the device card above the parameters, at the page's
        width, and neither in a scroll area of its own (no boxes in boxes)."""
        self._body.setDirection(QBoxLayout.Direction.TopToBottom)
        self._catalog_container.setMinimumWidth(0)
        self._catalog_container.setMaximumWidth(_NO_MAXIMUM_WIDTH_PX)
        card_shown = not self._card_scroll.isHidden()  # hidden while no device is picked
        for scroll, layout in ((self._card_scroll, self._catalog_layout), (self._form_scroll, self._params_column)):
            index = layout.indexOf(scroll)
            inner = scroll.takeWidget()
            layout.insertWidget(index, inner, 1)
            layout.removeWidget(scroll)
            scroll.hide()  # out of the layout, but shown until it is deleted
            scroll.deleteLater()
        self._card.setVisible(card_shown)
        self._card_scroll = self._card  # what the catalog shows and hides
        self._form_scroll = None

    def kind(self) -> str:
        """The kind chosen, as the scenario file writes it ("star_tracker")."""
        return self.kind_combo.currentData()

    # -- form ----------------------------------------------------------
    @staticmethod
    def _default_params(kind: str) -> dict:
        """A working starting point: every REQUIRED parameter at its example, and the
        optional ones a device of this kind cannot do without (:data:`_STARTER_KEYS`)."""
        starter = _STARTER_KEYS.get(kind, ())
        return {spec.key: spec.example for spec in _KIND_PARAM_SPECS.get(kind, [])
                if spec.required or spec.key in starter}

    @property
    def _vector_boxes(self) -> dict:
        return self.param_form.vector_boxes

    def _build_form(self, kind: str, params: dict) -> None:
        # Only the models Basilisk's factories build: any other name made them exit() (audit H2).
        options = {"rw_type": (list(RW_TYPES), False), "thruster_type": (list(THRUSTER_TYPES), False)}
        specs = _KIND_PARAM_SPECS.get(kind, [])
        self.param_form.set_specs(specs, params, options=options, empty_text="This kind has no parameters.")
        # A kind of a newer version: its template would only drop what the file has.
        for widget in (self.params_legend, self.reset_template_button):
            widget.setHidden(not specs)

    def _update_hint(self, kind: str) -> None:
        text = _hint_text(kind)
        self.hint_label.setText(text)
        self.hint_label.setVisible(bool(text))

    def _on_kind_changed(self, kind: str) -> None:
        self._kind_params[self._current_kind] = self.param_form.params()
        self._current_kind = kind
        self._build_form(kind, self._kind_params.get(kind, self._default_params(kind)))
        self._rebuild_catalog_row(kind)
        self._update_hint(kind)

    # -- catalog -------------------------------------------------------
    def _rebuild_catalog_row(self, kind: str) -> None:
        entries = catalog_entries_for_kind(kind)
        self._catalog_container.setVisible(bool(entries))
        self.catalog_combo.blockSignals(True)
        self.catalog_combo.clear()
        self.catalog_combo.addItem("None (custom values)")
        for entry in entries:
            self.catalog_combo.addItem(entry.display_name)
        self.catalog_combo.setCurrentIndex(0)
        self.catalog_combo.blockSignals(False)
        self._current_catalog_entries = entries
        self._on_catalog_selection_changed(0)

    def _on_catalog_selection_changed(self, index: int) -> None:
        entries = getattr(self, "_current_catalog_entries", [])
        if index <= 0 or index - 1 >= len(entries):
            self.catalog_info_label.setText("")
            self._card_scroll.setVisible(False)
            self.apply_catalog_button.setEnabled(False)
            return
        entry = entries[index - 1]
        self._card_scroll.setVisible(True)
        self.apply_catalog_button.setEnabled(True)
        self.catalog_info_label.setText(_device_card_html(entry))

    def _restyle(self, _mode: str = "") -> None:
        """Rebuild the device card's rich text in the theme in use."""
        self._on_catalog_selection_changed(self.catalog_combo.currentIndex())

    def _on_apply_catalog_entry(self) -> None:
        entries = getattr(self, "_current_catalog_entries", [])
        index = self.catalog_combo.currentIndex()
        if index <= 0 or index - 1 >= len(entries):
            return
        entry = entries[index - 1]
        params = {**self._default_params(entry.kind), **entry.params}
        self._build_form(entry.kind, params)
        self.param_form.changed.emit()  # the new values are an edit, as typed ones are

    def _on_reset_template(self) -> None:
        kind = self.kind()
        self._build_form(kind, self._default_params(kind))
        self.param_form.changed.emit()

    # -- result --------------------------------------------------------
    def _on_name_changed(self, text: str) -> None:
        """Live inline feedback (see gui.feedback / spacecraft_editor.py's
        own ``_on_name_changed`` for the identical pattern this mirrors)."""
        name = text.strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
        elif name in self._other_names:
            mark_invalid(self.name_edit, f"{name!r} already exists")
        else:
            clear_invalid(self.name_edit)

    def _on_accept(self) -> None:
        # Validated here, before closing: a duplicate or empty name used to
        # be noticed only by the caller, after every edit was gone.
        name = self.name_edit.text().strip()
        if not name:
            mark_invalid(self.name_edit, "Name must not be empty")
            self.name_edit.setFocus()
            return
        if name in self._other_names:
            mark_invalid(self.name_edit, f"{name!r} already exists")
            self.name_edit.setFocus()
            return
        try:
            self.to_dataclass()
        except ValueError as exc:
            show_dialog_error(self, f"These settings are not valid: {exc}")
            return
        self.accept()

    def to_dataclass(self):
        name = self.name_edit.text().strip()
        if not name:
            raise ValueError("name must not be empty")
        kind = self.kind()
        params = self.param_form.params()
        missing = _missing_required_keys(kind, params)
        if missing:
            raise ValueError(
                f"{kind!r} is missing required params key(s): {', '.join(missing)} – "
                "use 'Reset to template' for a working example"
            )
        return self._item_cls(kind=kind, name=name, params=params, mount=copy.deepcopy(self._mount))


def _show_item(row: QListWidgetItem, item) -> QListWidgetItem:
    """A device's row: its kind's label and its own name ("Star tracker:
    st-1"); the kind's code, as the scenario file writes it, on hover."""
    row.setText(f"{kind_label(item.kind)}: {item.name}")
    row.setToolTip(f"kind: {item.kind}")
    return row


def _list_item(item) -> QListWidgetItem:
    return _show_item(QListWidgetItem(), item)


class SensorActuatorListWidget(QWidget):
    """A list of :class:`SensorConfig` or :class:`ActuatorConfig` (pass the
    class and its kind whitelist), with Add and Remove; the selected
    device's form is under the list and applies its edits as they are made
    (UI overhaul M4b, :class:`gui.inline_form.InlineForm`).
    """

    changed = Signal()

    def __init__(self, item_cls, kind_choices, parent: QWidget | None = None):
        super().__init__(parent)
        self._item_cls = item_cls
        self._kind_choices = kind_choices
        self._items: list = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget)

        button_row = QHBoxLayout()
        self.add_button = QPushButton("Add")
        self.add_button.setToolTip("Add a device of the first kind, with its template's values: its form opens "
                                   "below.")
        self.remove_button = QPushButton("Remove")
        button_row.addWidget(self.add_button)
        button_row.addWidget(self.remove_button)
        button_row.addStretch(1)  # buttons at their own width, not a third of a wide page each
        layout.addLayout(button_row)
        self.inline = InlineForm(self.list_widget, self._form_for, self._read_form)
        # The owner makes this widget the scope of its list (sensors, actuators): Add, Remove and the
        # list edit the list itself, the form of row n its item [n] (gui.field_paths).
        for widget in (self.list_widget, self.add_button, self.remove_button):
            tag(widget, "")
        self.inline.applied.connect(self._on_applied)
        layout.addWidget(self.inline)

        self.add_button.clicked.connect(self._on_add)
        self.remove_button.clicked.connect(self._on_remove)
        self.list_widget.itemDoubleClicked.connect(lambda _item: self._focus_form())

    def _refresh_list(self) -> None:
        # Quiet while the rows are rebuilt: clear() reports rows already gone
        # as current, and the inline form must not be built for one.
        blocked = self.list_widget.blockSignals(True)
        try:
            self.list_widget.clear()
            for item in self._items:
                self.list_widget.addItem(_list_item(item))
        finally:
            self.list_widget.blockSignals(blocked)

    def _existing_names(self, exclude_row: int | None = None) -> set:
        return {item.name for i, item in enumerate(self._items) if i != exclude_row}

    def _new_item(self):
        """A device of the first kind with its template's parameters, and a
        name not taken ("star_tracker-2" after "star_tracker-1")."""
        kind = list(self._kind_choices)[0]
        existing, n = self._existing_names(), 1
        while f"{kind}-{n}" in existing:
            n += 1
        return self._item_cls(kind=kind, name=f"{kind}-{n}", params=_ItemEditorDialog._default_params(kind))

    def _on_add(self) -> None:
        """Add a device and open its form (no dialog first, M4b): Remove or
        Undo take back one not wanted."""
        self.inline.flush()
        new_item = self._new_item()
        self._items.append(new_item)
        self._refresh_list()
        self.list_widget.setCurrentRow(len(self._items) - 1)
        show_toast(self.window(), f"Added {kind_label(new_item.kind)}: {new_item.name!r}")
        self.changed.emit()
        self._focus_form()

    def _form_for(self, row: int) -> _ItemEditorDialog:
        form = _ItemEditorDialog(self._item_cls, self._kind_choices, item=self._items[row], parent=self,
                                 other_names=sorted(self._existing_names(exclude_row=row)))
        form.embed_in_page()
        return form

    def _read_form(self, form: _ItemEditorDialog, row: int):
        item = form.to_dataclass()
        if item.name in self._existing_names(exclude_row=row):
            raise ValueError(f"a device named {item.name!r} already exists")
        return item

    def _on_applied(self, row: int, item) -> None:
        if not 0 <= row < len(self._items) or item == self._items[row]:
            return
        self._items[row] = item
        _show_item(self.list_widget.item(row), item)
        self.changed.emit()

    def _focus_form(self) -> None:
        if self.inline.form is not None:
            self.inline.form.kind_combo.setFocus()

    def _on_remove(self) -> None:
        row = self.list_widget.currentRow()
        if row < 0:
            return
        self.inline.discard()  # its row goes: an edit it holds goes with it
        item = self._items[row]
        del self._items[row]
        self._refresh_list()
        show_toast(self.window(), f"Removed {kind_label(item.kind)}: {item.name!r}", kind="info")
        self.changed.emit()

    def to_list(self) -> list:
        return list(self._items)

    def set_mounts(self, mounts: dict) -> None:
        """Give each device named in ``mounts`` that mount (the 3D model
        editor's Equipment tab edits them); the open form is rebuilt so it
        does not write the old mount back."""
        self.inline.flush()
        changed = False
        for row, item in enumerate(self._items):
            if item.name in mounts and getattr(item, "mount", None) != mounts[item.name]:
                self._items[row] = dataclasses.replace(item, mount=copy.deepcopy(mounts[item.name]))
                changed = True
        if changed:
            row = self.list_widget.currentRow()
            if row >= 0:
                self.inline.show_row(row)
            self.changed.emit()

    def add_items(self, items: list) -> None:
        """Append ``items`` (devices made elsewhere, e.g. found in an
        IDM-CIC model) after the open form's edits are kept."""
        if not items:
            return
        self.inline.flush()
        self._items = list(self._items) + list(items)
        self._refresh_list()
        self.changed.emit()

    def from_list(self, items: list) -> None:
        self.inline.discard()  # another spacecraft's devices: the form of one of these is gone
        self._items = list(items)
        self._refresh_list()
