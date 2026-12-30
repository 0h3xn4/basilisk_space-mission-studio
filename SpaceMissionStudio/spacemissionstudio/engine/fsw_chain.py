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
"""Builds the modules of a spacecraft's own flight software chain
(``schema.flight_software``, FSW review slice SW-22). Each is an unchanged
Basilisk module, set up through its Python interface, or the user's own
controller (``engine.designed_controller``); the messages connect by their
type (the newest one before the module).

* :func:`build_references`: between the guidance's reference attitude and
  ``attTrackingError``.
* :func:`build_control`: after the guidance message, up to the torque
  command. It returns the module whose ``cmdTorqueOutMsg`` the actuators
  read, which stands where ``mrpFeedback`` stands without a chain.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

from ..schema.attitude_controllers import uses_control_gains
from ..schema.flight_software import CHAIN_MODULES, CONTROL, DESIGNED, REFERENCE, chain_labels
from . import build_journal, control_gains, designed_controller

#: Message type -> the attribute that writes it, in every module of the catalogue.
_OUTPUTS = {"AttRefMsg": "attRefOutMsg", "RateCmdMsg": "rateCmdOutMsg", "CmdTorqueBodyMsg": "cmdTorqueOutMsg"}
#: Message type -> the attribute that reads it.
_INPUTS = {"AttRefMsg": "attRefInMsg", "AttGuidMsg": "guidInMsg", "RateCmdMsg": "rateSteeringInMsg",
           "CmdTorqueBodyMsg": "cmdTorqueInMsg"}
_READS_VEHICLE = ("mrpPD", "rateServoFullNonlinear", DESIGNED)
_READS_WHEELS = ("rateServoFullNonlinear", DESIGNED)


def _stage(section, stage: str) -> list[tuple[int, str, Any]]:
    """``(place in the chain, name, module)`` of the modules of ``stage``."""
    if section is None:
        return []
    return [(k, label, module) for k, (label, module) in enumerate(zip(chain_labels(section.chain), section.chain))
            if CHAIN_MODULES[module.module].stage == stage]


def _new(tag: str, label: str, config, inertia_kg_m2, at: str):
    """The Basilisk module of ``config`` with its values set and recorded."""
    module = getattr(import_module(f"Basilisk.fswAlgorithms.{config.module}"), config.module)()
    module.ModelTag = f"{tag}_{label}"
    gains = control_gains.default_mrp_gains_for_inertia(inertia_kg_m2)
    for spec in CHAIN_MODULES[config.module].parameters:
        value = config.values(gains)[spec.name]
        value = [float(v) for v in value] if spec.size > 1 else float(value)
        setattr(module, spec.name, value)
        if build_journal.enabled():
            given = spec.name in config.params
            build_journal.record(module, spec.name, value,
                                 build_journal.FIELD if given else build_journal.ENGINE_DEFAULT,
                                 f"{at}.params.{spec.name}" if given else (
                                     "engine.control_gains: the default gain for the inertia" if spec.from_inertia
                                     else "schema.flight_software: the catalogue's default"), unit=spec.unit)
    return module


def _designed(tag: str, label: str, config, step_s: float, at: str):
    """The user's own controller, with its table and where each part of it is from recorded."""
    module = designed_controller.module(config.design, step_s)
    module.ModelTag = f"{tag}_{label}"
    if build_journal.enabled():
        for name in designed_controller.used_fields(config.design):
            build_journal.record(module, name, getattr(config.design, name), build_journal.FIELD, f"{at}.design.{name}")
        build_journal.record(module, "step", step_s, build_journal.FIELD, "sim_settings (the flight software's step)",
                             unit="s")
    return module


def _connect(module, message_type: str, source: tuple[Any, str]) -> None:
    message, link = source
    getattr(module, _INPUTS[message_type]).subscribeTo(message)
    if build_journal.enabled():
        build_journal.record(module, _INPUTS[message_type], link, build_journal.ENGINE_DEFAULT,
                             f"engine.fsw_chain: the newest {message_type} before the module")


def build_references(scSim, task_name: str, tag: str, section, reference_msg, reference, sc_index: int):
    """Adds the chain's reference modules after ``reference`` (the module of
    ``reference_msg``). Returns the last reference message and its module:
    the ones given when the chain has none."""
    for place, label, config in _stage(section, REFERENCE):
        module = _new(tag, label, config, None, f"spacecraft[{sc_index}].flight_software.chain[{place}]")
        _connect(module, "AttRefMsg", (reference_msg, f"{getattr(reference, 'ModelTag', '')}.attRefOutMsg"))
        scSim.AddModelToTask(task_name, module)
        reference_msg, reference = module.attRefOutMsg, module
    return reference_msg, reference


def has_control(section) -> bool:
    """Whether the chain has a module after the guidance message."""
    return bool(_stage(section, CONTROL))


def needs_app_controller(section) -> bool:
    """Whether ``mrpFeedback`` still controls: the chain writes no torque, or
    its first control module reads one."""
    return uses_control_gains(section)


def build_control(scSim, task_name: str, tag: str, section, guid: tuple[Any, str], veh_config_msg, step_s: float,
                  inertia_kg_m2, sc_index: int, app_controller=None, rw_config_msg=None, rw_speed_msg=None,
                  inertia_paths: str = ""):
    """Adds the chain's control modules. ``guid`` is the guidance message and
    its name; ``app_controller`` the ``mrpFeedback`` when
    :func:`needs_app_controller`; ``inertia_paths`` the fields that the
    inertia comes from. Returns the module that writes the torque
    command."""
    newest = {"AttGuidMsg": guid}
    last = app_controller
    if app_controller is not None:
        newest["CmdTorqueBodyMsg"] = (app_controller.cmdTorqueOutMsg, f"{app_controller.ModelTag}.cmdTorqueOutMsg")
    for place, label, config in _stage(section, CONTROL):
        spec = CHAIN_MODULES[config.module]
        at = f"spacecraft[{sc_index}].flight_software.chain[{place}]"
        module = (_designed(tag, label, config, step_s, at) if config.module == DESIGNED
                  else _new(tag, label, config, inertia_kg_m2, at))
        for message_type in spec.inputs:
            _connect(module, message_type, newest[message_type])
        if config.module == "lowPassFilterTorqueCommand":
            module.h = step_s
            if build_journal.enabled():
                build_journal.record(module, "h", step_s, build_journal.FIELD,
                                     "sim_settings (the flight software's step)", unit="s")
        _connect_vehicle(module, config.module, tag, veh_config_msg, rw_config_msg, rw_speed_msg, inertia_kg_m2,
                         inertia_paths or f"spacecraft[{sc_index}].inertia_kg_m2")
        scSim.AddModelToTask(task_name, module)
        newest[spec.output] = (getattr(module, _OUTPUTS[spec.output]), f"{module.ModelTag}.{_OUTPUTS[spec.output]}")
        if spec.output == "CmdTorqueBodyMsg":
            last = module
    return last


def _connect_vehicle(module, kind: str, tag: str, veh_config_msg, rw_config_msg, rw_speed_msg, inertia_kg_m2,
                     inertia_paths: str) -> None:
    """The inertia and the wheels, for the modules that read them."""
    from . import fsw

    record = build_journal.record if build_journal.enabled() else None
    if kind in _READS_VEHICLE:
        module.vehConfigInMsg.subscribeTo(veh_config_msg)
        if record is not None:
            record(module, "vehConfigInMsg", fsw.VEHICLE_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
                   "engine.fsw: the inertia of the flight software")
            if inertia_kg_m2 is not None:  # the values of that message, which an exported script writes
                record(module, "vehConfigInMsg.ISCPntB_B", [float(v) for v in inertia_kg_m2], build_journal.FIELD,
                       f"{inertia_paths} (the hub's inertia and the undeflected arrays', "
                       "engine.solar_arrays.fsw_inertia_kg_m2)", unit="kg*m^2")
    if kind in _READS_WHEELS and rw_config_msg is not None:
        module.rwParamsInMsg.subscribeTo(rw_config_msg)
        module.rwSpeedsInMsg.subscribeTo(rw_speed_msg)
        if record is not None:
            record(module, "rwParamsInMsg", fsw.RW_CONFIG_LINK, build_journal.ENGINE_DEFAULT,
                   "engine.fsw: the wheels, for their gyroscopic torque")
            record(module, "rwSpeedsInMsg", f"{tag}_reactionWheels.rwSpeedOutMsg", build_journal.ENGINE_DEFAULT,
                   "engine.fsw: the wheel speeds")
