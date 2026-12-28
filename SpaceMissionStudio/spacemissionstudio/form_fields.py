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

"""What a form shows where that is not the record itself, and the record
back from it: a form keeps what each of its fields holds, also of those
that do not apply now, and the scenario only what applies. The C++ pages
(``cpp/pages``) show these fields, as a dict that JSON can hold."""

from __future__ import annotations

import math

from .schema import power_modes
from .schema.command import (
    EVENT_VALUES,
    PASS_EVENT_KINDS,
    SUPPORTED_BURN_STEERINGS,
    SUPPORTED_BURN_TIMINGS,
    SUPPORTED_BURNS,
    SUPPORTED_EVENT_KINDS,
    Command,
)
from .schema.scenario import (
    ATMOSPHERE_DISPERSION_QUANTITIES,
    ATTRIBUTE_DISPERSION_QUANTITIES,
    DISPERSION_KINDS_BY_QUANTITY,
    DISPERSION_QUANTITIES,
    ORBIT_ELEMENT_SPREAD_KEYS,
    SPREAD_ONLY_DISPERSION_QUANTITIES,
    DispersionConfig,
    MonteCarloRequirementConfig,
)
from .schema.sweep import SweepVariableConfig

STEP_CONTROLLERS = ("station_keeping", "phasing_keeping", "constant_thrust", power_modes.TARGET_CONTROLLER)
# What a new step of each kind has (schema.command). An assignment's target is in its three parts here, and its value
# once as a number and once as the name of a system mode.
_NEW_STEPS = {
    "propagate": {"stop_condition": "duration", "duration_days": 1.0, "stop_epoch_utc": "",
                  "event_kind": SUPPORTED_EVENT_KINDS[0], "spacecraft": "", "ground_station": "",
                  "true_anomaly_deg": 0.0, "altitude_km": 500.0, "distance_km": 7000.0, "latitude_deg": 0.0},
    "maneuver": {"spacecraft": "", "delta_v_m_s": [0.0, 0.0, 0.0], "frame": "inertial", "burn": SUPPORTED_BURNS[0],
                 "thrust_n": 1.0, "isp_s": 220.0, "burn_time_s": 0.0, "timing": SUPPORTED_BURN_TIMINGS[0],
                 "steering": SUPPORTED_BURN_STEERINGS[0]},
    "lambert_transfer": {"spacecraft": "", "target_position_m": [0.0, 0.0, 0.0], "time_of_flight_s": 3600.0,
                         "num_revolutions": 0, "max_distance_target_m": 1000.0, "min_orbit_radius_m": 0.0},
    "assignment": {"spacecraft": "", "controller": STEP_CONTROLLERS[0], "parameter": "thrust_n", "value": 0.0,
                   "mode": ""},
    "report": {"series": []},
    "if": {"condition": ""},
    "while": {"condition": ""},
    "script_block": {"code": ""},
}
_STOP_FIELDS = {"duration": ("duration_days",), "epoch": ("stop_epoch_utc",),
                "event": ("event_kind", "spacecraft")}
_FINITE_BURN_FIELDS = ("burn", "thrust_n", "isp_s", "burn_time_s", "timing", "steering")


def step_fields(command: Command, spacecraft: list[str], stations: list[str]) -> dict:
    """What the form of the mission step ``command`` shows: its parameters,
    and what a new step has for those that it does not have. A step that
    names no spacecraft or station gets the scenario's first one."""
    fields = {name: command.params.get(name, value) for name, value in _NEW_STEPS[command.kind].items()}
    if command.kind == "maneuver":
        fields["burn_time_s"] = fields["burn_time_s"] or 0.0
    if command.kind == "assignment":
        parts = str(command.params.get("target", "")).split(".")
        if len(parts) == 3:
            fields |= {"spacecraft": parts[0], "parameter": parts[2],
                       "controller": parts[1] if parts[1] in STEP_CONTROLLERS else STEP_CONTROLLERS[0]}
        value = fields["value"]
        fields |= {"mode": value, "value": 0.0} if isinstance(value, str) else {"mode": ""}
    for name, offered in (("spacecraft", spacecraft), ("ground_station", stations)):
        if name in fields and not fields[name] and offered:
            fields[name] = offered[0]
    return fields


def step_params(kind: str, fields: dict) -> dict:
    """The parameters of a mission step from the ``fields`` of its form (:func:`step_fields`), without those that do
    not apply."""
    held = {name: float(fields[name]) if isinstance(value, float) else fields[name]
            for name, value in _NEW_STEPS[kind].items()}
    if kind == "assignment":
        target = ".".join(held[part] for part in ("spacecraft", "controller", "parameter"))
        return {"target": target,
                "value": held["mode"] if held["parameter"] == power_modes.TARGET_PARAMETER else held["value"]}
    if kind == "propagate":
        stop = held["stop_condition"]
        used = ["stop_condition", *_STOP_FIELDS[stop]]
        if stop == "event" and held["event_kind"] in PASS_EVENT_KINDS:
            used.append("ground_station")
        elif stop == "event" and held["event_kind"] in EVENT_VALUES:
            used.append(EVENT_VALUES[held["event_kind"]][0])
        held = {name: held[name] for name in used}
    elif kind == "maneuver":
        finite = held["burn"] == "finite"  # an impulsive burn is saved without what only a finite one has
        left_out = [name for name in _FINITE_BURN_FIELDS if not finite or (name == "burn_time_s" and not held[name])]
        held = {name: value for name, value in held.items() if name not in left_out}
    for name in {"delta_v_m_s", "target_position_m"} & held.keys():
        held[name] = [float(value) for value in held[name]]
    for name in {"stop_epoch_utc", "condition"} & held.keys():
        held[name] = held[name].strip()
    return held


# The quantities whose bounds the form shows in degrees and the file keeps in radians (decision MC-24).
DEGREE_BOUND_QUANTITIES = ("attitude_sigma_bn",)
_RANGE_KINDS = ("uniform", "uniform_euler_mrp")


def dispersion_fields(item: DispersionConfig | None, spacecraft: list[str]) -> dict:
    """What the form of a dispersion shows, a new one's with None. One that
    is of no spacecraft gets the first of ``spacecraft``, for a quantity that needs one."""
    first = spacecraft[0] if spacecraft else None
    quantity = DISPERSION_QUANTITIES[0]
    fields = {"spacecraft": first, "quantity": quantity, "kind": DISPERSION_KINDS_BY_QUANTITY[quantity][0], "bounds": [0.0, 1.0], "mean": 0.0,
              "std_deviation": 1.0, "element_spread": dict.fromkeys(ORBIT_ELEMENT_SPREAD_KEYS, 0.0),
              "angle_std_deg": 0.0, "target": ""}
    if item is None:
        return fields
    fields |= {"spacecraft": item.spacecraft or first, "quantity": item.quantity, "kind": item.kind,
               "target": item.target}
    fields |= {name: value for name in ("mean", "std_deviation", "angle_std_deg")
               if (value := getattr(item, name)) is not None}
    if item.bounds:
        degrees = item.quantity in DEGREE_BOUND_QUANTITIES
        fields["bounds"] = [math.degrees(bound) if degrees else bound for bound in item.bounds]
    fields["element_spread"] |= {key: value for key, value in (item.element_spread or {}).items()
                                 if key in ORBIT_ELEMENT_SPREAD_KEYS}
    return fields


def dispersion_of(fields: dict, was: DispersionConfig | None) -> DispersionConfig:
    """The dispersion of a form's ``fields``. ``was``: the one that the form
    opened with, whose bounds in radians stay as they were read while the
    form shows them unchanged."""
    quantity, kind = fields["quantity"], fields["kind"]
    orbit, attribute = quantity == "orbit_elements", quantity in ATTRIBUTE_DISPERSION_QUANTITIES
    unowned = attribute or quantity in ATMOSPHERE_DISPERSION_QUANTITIES
    if not unowned and not fields["spacecraft"]:
        raise ValueError("this scenario has no spacecraft to disperse yet – add one first")
    bounds = [float(bound) for bound in fields["bounds"]]
    if quantity in DEGREE_BOUND_QUANTITIES:
        read = was.bounds if was is not None and was.quantity == quantity and was.bounds else [None, None]
        bounds = [old if old is not None and math.degrees(old) == bound else math.radians(bound)
                  for bound, old in zip(bounds, read)]
    return DispersionConfig(
        spacecraft="" if unowned else fields["spacecraft"], quantity=quantity, kind=kind,
        bounds=bounds if kind in _RANGE_KINDS and not orbit else None,
        mean=float(fields["mean"]) if kind == "normal" and quantity not in SPREAD_ONLY_DISPERSION_QUANTITIES else None,
        std_deviation=float(fields["std_deviation"]) if kind == "normal" and not orbit else None,
        element_spread={key: float(value) for key, value in fields["element_spread"].items() if value > 0}
        if orbit else None,
        angle_std_deg=float(fields["angle_std_deg"]) if quantity == "inertia_kg_m2" else None,
        target=fields["target"].strip() if attribute else "")


def requirement_fields(item: MonteCarloRequirementConfig) -> dict:
    """What the form of a requirement shows: its limit once, beside its kind."""
    below = item.at_most is not None and item.at_least is None
    return {"name": item.name, "spacecraft": item.spacecraft, "outcome": item.outcome,
            "limit_kind": "at_most" if below else "at_least", "limit": item.at_most if below else item.at_least,
            "confidence": item.confidence, "max_probability": item.max_probability}


def requirement_of(fields: dict) -> MonteCarloRequirementConfig:
    """The requirement of a form's ``fields``. Its limit and confidence may
    still be None: the scenario's check refuses that, naming the field, so a
    user can fill the form in any order."""
    numbers = {name: None if fields[name] is None else float(fields[name])
               for name in ("limit", "confidence", "max_probability")}
    limit = {fields["limit_kind"]: numbers.pop("limit")}
    return MonteCarloRequirementConfig(name=fields["name"].strip(), spacecraft=fields["spacecraft"],
                                       outcome=fields["outcome"], **limit, **numbers)


def sweep_variable_fields(item: SweepVariableConfig) -> dict:
    """What the form of a sweep's variable shows: a list as its text, and a range."""
    listed = item.values is not None
    numbers = {name: value for name, value in (("start", item.start), ("stop", item.stop), ("count", item.count))
               if value is not None and not listed}
    return {"value": item.value, "target": item.target, "given": "list" if listed else "range",
            "values": ", ".join(f"{value:g}" for value in item.values or []),
            "start": 0.0, "stop": 1.0, "count": 5} | numbers


def sweep_variable_of(fields: dict) -> SweepVariableConfig:
    """The variable of a form's ``fields``. ValueError: a word of the list is no number."""
    if fields["given"] == "list":
        return SweepVariableConfig(value=fields["value"], target=fields["target"], values=parse_values(fields["values"]))
    return SweepVariableConfig(value=fields["value"], target=fields["target"], start=float(fields["start"]),
                               stop=float(fields["stop"]), count=fields["count"])


def parse_values(text: str) -> list[float]:
    """The numbers of ``"400, 500 600"`` (commas, semicolons or spaces
    between them). Raises ``ValueError`` naming a word that is not one."""
    words = [w for w in text.replace(";", " ").replace(",", " ").split() if w]
    numbers = []
    for word in words:
        try:
            numbers.append(float(word))
        except ValueError:
            raise ValueError(f"values: {word!r} is not a number") from None
    if not numbers:
        raise ValueError("values: give at least one number")
    return numbers
