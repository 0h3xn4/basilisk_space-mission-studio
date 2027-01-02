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

"""Where each exported value comes from: the scenario field, the GUI
control that edits it, or the tool's fixed choice in ``engine.fsw``.

The generator writes this into the export's traceability table (GUI
parameter -> scenario path -> config symbol -> source file). A module
field that is not listed here keeps the value the Basilisk module starts
with (its constructor zeroes the configuration struct), which the table
says.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schema.flight_software import CHAIN_MODULES, DESIGNED

_EDITOR = "Scenario > Spacecraft > (name)"  # the spacecraft's page, as the window names it
_CHAIN = "Software > Modules and modes"
_POINTING = f"{_EDITOR} > Attitude > Pointing parameters"
_GAINS = f"{_EDITOR} > Attitude > Control gains (MRP feedback)"
_DUMPING = f"{_EDITOR} > Attitude > Momentum dumping"
_MTB = f"{_EDITOR} > Attitude > Magnetic momentum management"

@dataclass(frozen=True)
class Source:
    scenario_path: str | None  # under spacecraft[<name>]; None for the tool's own constant
    gui: str  # where the user edits it, or "-"
    note: str = ""


MODULE_FIELDS: dict[tuple[str, str], Source] = {
    ("inertial3D", "sigma_R0N"): Source("fsw_params.sigma_R0N", f"{_POINTING}: Target attitude (MRP)"),
    ("velocityPoint", "mu"): Source(None, "-", "gravitational parameter of gravity.central_body (Basilisk)"),
    ("sunSafePoint", "sHatBdyCmd"): Source("fsw_params.sHatBdyCmd", f"{_POINTING}: Axis to point at the Sun"),
    ("sunSafePoint", "minUnitMag"): Source("fsw_params.min_unit_mag", f"{_POINTING}: Min. sun-sensor signal"),
    ("sunSafePoint", "sunAxisSpinRate"): Source("fsw_params.sun_axis_spin_rate_rad_s",
                                                f"{_POINTING}: Spin rate about the Sun axis"),
    ("locationPointing", "pHat_B"): Source("fsw_params.pHat_B", f"{_POINTING}: Pointing axis"),
    ("locationPointing", "useBoresightRateDamping"): Source(None, "-", "fixed at 1 by engine.fsw.build_guidance"),
    ("mrpFeedback", "K"): Source("control_params.K", f"{_GAINS}: Attitude gain K",
                                 "when unset: engine.fsw's default, scaled by the inertia"),
    ("mrpFeedback", "P"): Source("control_params.P", f"{_GAINS}: Rate gain P",
                                 "when unset: engine.fsw's default, scaled by the inertia"),
    ("mrpFeedback", "Ki"): Source("control_params.Ki", f"{_GAINS}: Integral gain Ki", "when unset: -1 (off)"),
    ("mrpFeedback", "integralLimit"): Source("control_params.integral_limit", f"{_GAINS}: Integral limit"),
    ("rwMotorTorque", "controlAxes_B"): Source(None, "-", "fixed: all three body axes (engine.fsw)"),
    ("thrForceMapping", "controlAxes_B"): Source(None, "-", "fixed: all three body axes (engine.fsw)"),
    ("thrForceMapping", "thrForceSign"): Source(None, "-", "fixed at 1 (engine.fsw)"),
    ("thrForceMapping", "angErrThresh"): Source(None, "-", "3.15 for momentum dumping (engine.fsw), else 0"),
    ("thrFiringSchmitt", "thrMinFireTime"): Source(None, "-", "fixed at 0.002 s (engine.fsw)"),
    ("thrFiringSchmitt", "level_on"): Source(None, "-", "fixed at 0.75 (engine.fsw)"),
    ("thrFiringSchmitt", "level_off"): Source(None, "-", "fixed at 0.25 (engine.fsw)"),
    ("thrMomentumManagement", "hs_min"): Source("momentum_dumping.hs_max", f"{_DUMPING}: hs_max"),
    ("thrMomentumDumping", "maxCounterValue"): Source("momentum_dumping.max_counter_value",
                                                      f"{_DUMPING}: max_counter_value"),
    ("thrMomentumDumping", "thrMinFireTime"): Source("momentum_dumping.thr_min_fire_time",
                                                     f"{_DUMPING}: thr_min_fire_time"),
    ("tamComm", "dcm_BS"): Source(None, "-", "fixed: identity (engine.fsw)"),
    ("rodMomentumManagement", "wheelSpeedBiases"): Source("magnetic_momentum_management.wheel_speed_biases_rad_s",
                                                          f"{_MTB}: wheel speed biases"),
    ("rodMomentumManagement", "cGain"): Source("magnetic_momentum_management.c_gain", f"{_MTB}: c_gain"),
}

# The fixed configuration messages, by payload type.
CONSTANT_MESSAGES: dict[str, Source] = {
    "VehicleConfig": Source("inertia_kg_m2", f"{_EDITOR} > Mass and drag > Center of mass and moments of inertia",
                            "plus each flexible solar array's undeflected inertia (engine.solar_arrays) and each arm "
                            "or boom segment's where it starts (engine.arms)"),
    "RWArrayConfig": Source("actuators[kind=reaction_wheel].params", f"{_EDITOR} > Sensors and actuators",
                            "through Basilisk's simIncludeRW.rwFactory"),
    "THRArrayConfig": Source("actuators[kind=thruster].params", f"{_EDITOR} > Sensors and actuators",
                             "through Basilisk's simIncludeThruster.thrusterFactory"),
    "MTBArrayConfig": Source("actuators[kind=magnetic_torque_rod].params", f"{_EDITOR} > Sensors and actuators"),
    "CSSConfig": Source("sensors[kind=coarse_sun_sensor].params.nHat_B", f"{_EDITOR} > Sensors and actuators"),
}


#: The fields of the user's own controller that are from its table -> the table's field.
_DESIGN_FIELDS = {
    "gain": "kp, kd, ki, matrix or states.d", "integralLimit": "integral_limit_deg_s", "deadbandAngle": "deadband_deg",
    "deadbandRate": "deadband_rate_deg_s", "maxTorque": "max_torque_n_m", "knownTorque": "known_torque_n_m",
    "gyroscopic": "gyroscopic", "referenceAcceleration": "reference_acceleration", "filterCount": "filters",
    "filterAxes": "filters", "filterValues": "filters", "stateCount": "states", "stateA": "states.a",
    "stateB": "states.b", "stateC": "states.c"}
_DESIGN = f"{_EDITOR} > Attitude > Controller > Your own design"


def module_field_source(python_name: str, field: str) -> Source | None:
    spec = CHAIN_MODULES.get(python_name)
    if spec is not None and any(p.name == field for p in spec.parameters):  # a module of the user's chain (SW-22)
        return Source(f"flight_software.chain[module={python_name}].params.{field}", _CHAIN,
                      "when unset: the default of schema.flight_software")
    if python_name == DESIGNED and field in _DESIGN_FIELDS:
        return Source(f"flight_software.chain[module={DESIGNED}].design: {_DESIGN_FIELDS[field]}", _DESIGN,
                      "made for the flight software's step (engine.designed_controller)")
    if python_name == DESIGNED and field == "stepTime":
        return Source("sim_settings (the flight software's step)", _DESIGN)
    return MODULE_FIELDS.get((python_name, field))
