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

"""What a page of the window shows beside the record that it edits: values
that are worked out from the record. Each function takes parts of the
scenario as the file writes them and gives plain values for JSON, by the
names that the C++ page knows (``cpp/pages``); it needs no window."""

from __future__ import annotations

from pathlib import Path

from .config import files, registry
from .engine import control_gains, ephemerides, scenario_checks
from .gui import units
from .schema.scenario import INTEGRATOR_TOLERANCE_PARAMETERS, ControlDesignConfig, SimSettings


def control_gains_values(params: dict, design: dict | None, inertia_kg_m2: list, fsw_step_s: float | None) -> dict:
    """For the page Attitude: the gains that stand in for missing ones, what
    the gains give about each axis, and those of the design. ``params`` and
    ``design``: the spacecraft's ``control_params`` and ``control_design``."""
    responses = control_gains.gain_response(params, inertia_kg_m2)
    values = {
        "gains without a tick": units.display_rows(control_gains.default_gains_rows(inertia_kg_m2)),
        "default gains": {key: float(f"{value:.4g}") for key, value
                          in control_gains.default_mrp_gains_for_inertia(inertia_kg_m2).items()},
        "what the gains give": control_gains.response_rows(responses),
        "notes on the gains": control_gains.gain_warnings(responses, fsw_step_s),
        "design does not fit": [], "designed gains": {}, "design of the gains": {}}
    if design is None:
        return values | {"design of the gains": _design_of(params, inertia_kg_m2)}
    wanted = ControlDesignConfig(**design)
    gains = control_gains.design_gains(wanted, inertia_kg_m2)
    if gains is None:
        return values | {"design gives": "The inertia needs three positive moments to work out K and P."}
    moment = control_gains.design_inertia(inertia_kg_m2, wanted.inertia_axis)  # [kg*m^2]
    problem = control_gains.design_mismatch(wanted, params, inertia_kg_m2)
    return values | {
        "design gives": f"Gives K {gains['K']:.6g} N·m and P {gains['P']:.6g} N·m·s for a moment of inertia of "
                        f"{moment:.4g} kg·m².",
        "designed gains": gains,
        "design does not fit": [f"{problem[0].upper()}{problem[1:]}."] if problem else []}


def _design_of(params: dict, inertia_kg_m2: list) -> dict:
    """The bandwidth and the damping ratio of the gains in force, to four figures."""
    gains = control_gains.applied_gains(params, inertia_kg_m2)
    moment = control_gains.design_inertia(inertia_kg_m2, ControlDesignConfig().inertia_axis)
    response = control_gains.axis_response("", gains["K"], gains["P"], moment) if moment else None
    if response is None:
        return {}
    return {"natural_frequency_hz": float(f"{response.natural_frequency_hz:.4g}"),
            "damping_ratio": float(f"{response.damping:.4g}")}


def sentence(text: str) -> str:
    """A warning as a sentence under a field: capital first letter, full stop."""
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")


def step_notes(settings: SimSettings) -> dict:
    """For the page Environment, under the integrator and the rates: the
    warnings Problems gives for them, as the fields are edited (None: none)."""
    integrator = scenario_checks.integrator_warnings(settings)
    record = scenario_checks.recording_rounded_warnings(settings)
    # A rate must be a whole number of dynamics steps (decision TRATE-1): said here, before the check refuses it.
    step_ns = max(1, round(settings.dynamics_task_rate_s * 1e9))  # [ns]
    wrong = [title for title, rate in (("environment", settings.environment_task_rate_s),
                                       ("flight software", settings.fsw_task_rate_s))
             if rate is not None and (round(rate * 1e9) < step_ns or round(rate * 1e9) % step_ns)]
    return {"integrator note": sentence(str(integrator[0])) if integrator else None,
            "record note": sentence(str(record[0])) if record else None,
            "rates note": f"The {' and '.join(wrong)} rate must be a whole number of dynamics steps "
                          f"({settings.dynamics_task_rate_s:g} s, {2 * settings.dynamics_task_rate_s:g} s, ...)."
            if wrong else None}


def tolerance_parameters(integrator: str) -> tuple[str, str] | None:
    """The names of the configuration's parameters for the (relative,
    absolute) tolerance of ``integrator``, or None: it takes fixed steps."""
    names = INTEGRATOR_TOLERANCE_PARAMETERS.get(integrator)
    return None if names is None else (f"dynamics.{names[0]}", f"dynamics.{names[1]}")


def tolerance_values(integrator: str, path: Path | None, overrides: dict) -> dict:
    """The tolerances in effect for ``integrator``, which can be set once the
    scenario names a project configuration file (``path``, which sets
    ``overrides``)."""
    names = tolerance_parameters(integrator)
    if names is None:
        off = (f"Off: {integrator} takes fixed steps, without an error tolerance. Choose rkf45, rkf78 or dp87 to "
               "set one.")
        return {"tolerances": [{"text": "", "tip": "", "off": off}] * 2, "tolerances note": None}
    off = None if path is not None else (
        "Off: the tolerances are parameters of the project configuration. Name or create a configuration file on "
        "Scenario › Assumptions to change them here.")
    return {"tolerances": [{"text": files.format_value(registry.effective(name, overrides)),
                            "tip": f"{registry.parameter(name).controls} Parameter {name}.", "off": off}
                           for name in names],
            "tolerances note":
                "The defaults. Name a configuration file on Scenario › Assumptions to change them." if path is None else
                f"Set in {path.name}." if any(name in overrides for name in names) else
                "The defaults; a value set here goes into the project configuration file."}


def ephemeris_note(name: str) -> dict:
    """Said while the ephemeris ``name`` is chosen and not installed."""
    missing = name != ephemerides.DEFAULT and ephemerides.installed(name) is None
    return {"ephemeris note": f"{name} is not installed on this computer: a run stops until it is. Download it here "
                              "or in Reference data, or import a copy there." if missing else None}


def sequence_note(length: str | None) -> dict:
    """Under Duration, with a Mission Sequence, whose steps decide how long
    the run is: ``length`` ("58 min + 2 event or condition stops")."""
    return {"duration note": None if length is None else
            f"The Mission Sequence decides how long the run is: {length}. The Duration must still cover it: the space "
            "weather for drag is loaded for the Duration and 10 days after it."}
