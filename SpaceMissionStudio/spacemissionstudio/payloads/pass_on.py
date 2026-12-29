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
"""Passing a payload's values on to the parts of a scenario that count in a
run (decisions PAY-7 to PAY-9): an instrument of the memory with its power,
a heat source of the thermal model, and the detector of the operations
planner. Nothing happens by itself: :func:`pass_on` changes a copy of the
scenario when the user asks for it, and the parts are ordinary ones that
can be edited or removed.

The instrument and the heat source have the payload's name. By that name
:func:`differences` finds those that no longer have its values.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass

from ..schema.operations import DetectorConfig
from ..schema.scenario import MAX_DATA_NAME_CHARS, InstrumentConfig
from ..schema.thermal import ThermalDissipationConfig
from . import design
from .geometry import PayloadError

#: What can be passed on, in the order that it is done.
PARTS = ("instrument", "heat", "detector")
_TOLERANCE = 0.005  # [-] a smaller difference is one of rounding
_WIDEST_DEG = 120.0  # [deg] the planner's largest field of view


@dataclass(frozen=True)
class State:
    """One of :data:`PARTS` on one spacecraft: what the payload gives, what
    the scenario has, and whether they agree."""

    part: str
    gives: str
    has: str = ""  # empty: nothing by this name
    same: bool = False
    problem: str = ""  # why it cannot be passed on; empty: it can

    @property
    def differs(self) -> bool:
        return bool(self.has) and not self.same


def _rounded(value: float) -> float:
    return float(f"{value:.6g}")


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= _TOLERANCE * max(abs(a), abs(b))


def _switched(scenario, spacecraft_name: str, name: str) -> bool:
    """Whether an activity of the operations plan switches the instrument ``name``."""
    section = scenario.operations
    return (section is not None and section.planned(spacecraft_name) is not None
            and any(name in kind.instruments for kind in section.activity_types))


def _instrument(scenario, payload, case, spacecraft) -> InstrumentConfig:
    """At work where a plan switches it, else the mean of an orbit: an
    instrument in a run works all the time."""
    at_work = _switched(scenario, spacecraft.name, payload.name)
    rate = case.rate_bps * (1.0 if at_work else payload.duty_cycle)
    power = (payload.power_w if at_work else case.mean_power_w) if spacecraft.power is not None else 0.0
    return InstrumentConfig(payload.name, _rounded(rate), _rounded(power))


def _instrument_text(item: InstrumentConfig) -> str:
    return f"{design.number_text(item.data_rate_bps / 1e6)} Mbit/s, {design.number_text(item.power_w)} W"


def _named(items, name: str):
    return next((item for item in items if item.name == name), None)


def _instrument_state(scenario, payload, case, spacecraft) -> State:
    new = _instrument(scenario, payload, case, spacecraft)
    mean = "" if _switched(scenario, spacecraft.name, payload.name) else ", the mean of an orbit"
    gives = f"{_instrument_text(new)}{mean}"
    if spacecraft.data_handling is None:
        return State("instrument", gives, problem=f"{spacecraft.name} has no memory. Add it on its Data handling page.")
    if new.data_rate_bps <= 0.0:
        return State("instrument", gives, problem="The payload makes no data.")
    if len(payload.name) > MAX_DATA_NAME_CHARS:
        return State("instrument", gives, problem=f"Its name is longer than {MAX_DATA_NAME_CHARS} characters.")
    old = _named(spacecraft.data_handling.instruments, payload.name)
    if old is None:
        return State("instrument", gives)
    same = _close(old.data_rate_bps, new.data_rate_bps) and _close(old.power_w, new.power_w)
    return State("instrument", gives, _instrument_text(old), same)


def _heat_w(dissipation, spacecraft) -> float | None:
    """[W] What the heat source gives; None when its load is another one."""
    if dissipation.power_w is not None:
        return dissipation.power_w
    kind, _, name = dissipation.source.partition(":")
    handling = spacecraft.data_handling
    item = _named(handling.instruments, name) if kind == "instrument" and handling is not None else None
    return item.power_w if item is not None else None


def _heat_state(payload, case, spacecraft) -> State:
    gives = f"{design.number_text(case.mean_power_w)} W, the mean of an orbit"
    if spacecraft.thermal is None or not spacecraft.thermal.nodes:
        return State("heat", gives, problem=f"{spacecraft.name} has no thermal model. Make it on Thermal.")
    if case.mean_power_w <= 0.0:
        return State("heat", gives, problem="The payload has no power: type it first.")
    old = _named(spacecraft.thermal.dissipations, payload.name)
    if old is None:
        return State("heat", gives)
    power = _heat_w(old, spacecraft)
    has = f"{design.number_text(power)} W" if power is not None else f"the load {old.source}"
    return State("heat", gives, f"{has}, in {old.node}", power is not None and _close(power, case.mean_power_w))


def _detector(payload) -> DetectorConfig | None:
    kind = design.KINDS[payload.kind]
    if kind.detector is None:
        return None
    pitch_um, focal_mm = kind.detector(payload.design)
    return DetectorConfig(_rounded(pitch_um), _rounded(focal_mm),
                          _rounded(min(_WIDEST_DEG, 2.0 * design.half_angles_deg(payload)[0])))


def _detector_text(item: DetectorConfig) -> str:
    values = ((item.pixel_pitch_um, "µm"), (item.focal_length_mm, "mm"), (item.field_of_view_deg, "deg"))
    return ", ".join(f"{design.number_text(value)} {unit}" for value, unit in values if value is not None) or "no value"


def _detector_state(scenario, payload, spacecraft) -> State | None:
    new = _detector(payload)
    if new is None:
        return None
    settings = scenario.operations.planned(spacecraft.name) if scenario.operations is not None else None
    if settings is None:
        return State("detector", _detector_text(new),
                     problem=f"The operations plan does not have {spacecraft.name}. Add it on Scenario › Operations.")
    old = settings.detector
    if old is None:
        return State("detector", _detector_text(new))
    pairs = [(getattr(old, name), getattr(new, name)) for name in ("pixel_pitch_um", "focal_length_mm", "field_of_view_deg")]
    return State("detector", _detector_text(new), _detector_text(old),
                 all(a is not None and _close(a, b) for a, b in pairs))


def _found(scenario, name: str, spacecraft_name: str):
    payload = scenario.payloads.payload(name) if scenario.payloads is not None else None
    if payload is None:
        raise PayloadError(f"the scenario has no payload {name!r}")
    spacecraft = _named(payload.carriers(scenario), spacecraft_name)
    if spacecraft is None:
        raise PayloadError(f"{spacecraft_name!r} does not carry {name!r}")
    return payload, spacecraft


def states(scenario, name: str, spacecraft_name: str, case=None) -> list[State]:
    """Each part that the payload ``name`` can pass on to ``spacecraft_name``.
    ``case`` is its :class:`~.design.DesignCase`, when it is known already."""
    payload, spacecraft = _found(scenario, name, spacecraft_name)
    case = case if case is not None else design.design_case(scenario, name)
    found = [_instrument_state(scenario, payload, case, spacecraft), _heat_state(payload, case, spacecraft),
             _detector_state(scenario, payload, spacecraft)]
    return [state for state in found if state is not None]


def nodes(spacecraft) -> list[str]:
    """The nodes of its thermal model that a payload's heat can go to."""
    return [node.name for node in spacecraft.thermal.nodes] if spacecraft.thermal is not None else []


def pass_on(scenario, name: str, spacecraft_name: str, parts, node: str = ""):
    """A copy of ``scenario`` in which ``spacecraft_name`` has the values of
    the payload ``name`` in each of ``parts``. ``node`` takes the heat; empty:
    the node that has it already. Raises :class:`PayloadError` with the reason
    when a part cannot be passed on."""
    for part in parts:
        if part not in PARTS:
            raise PayloadError(f"{part!r} is not one of {', '.join(PARTS)}")
    scenario = copy.deepcopy(scenario)
    payload, spacecraft = _found(scenario, name, spacecraft_name)
    case = design.design_case(scenario, name)
    known = {state.part: state for state in states(scenario, name, spacecraft_name, case)}
    for part in (part for part in PARTS if part in parts):
        if part not in known:
            raise PayloadError(f"{name} has no {part} to pass on")
        if known[part].problem:
            raise PayloadError(known[part].problem)
        if part == "instrument":
            _set_instrument(_instrument(scenario, payload, case, spacecraft), spacecraft.data_handling.instruments)
        elif part == "heat":
            _set_heat(payload, case, spacecraft, node)
        else:
            scenario.operations.planned(spacecraft_name).detector = _detector(payload)
    return scenario


def _set_instrument(new: InstrumentConfig, instruments: list) -> None:
    old = _named(instruments, new.name)
    if old is None:
        instruments.append(new)
    else:  # what it has in its memory at the start stays
        old.data_rate_bps, old.power_w = new.data_rate_bps, new.power_w


def _set_heat(payload, case, spacecraft, node: str) -> None:
    """The heat follows the instrument's load where that has the same power, so both are changed in one place."""
    old = _named(spacecraft.thermal.dissipations, payload.name)
    node = node or (old.node if old is not None else "")
    if node not in nodes(spacecraft):
        raise PayloadError(f"give the node that takes the heat, one of {', '.join(nodes(spacecraft))}")
    handling = spacecraft.data_handling
    item = _named(handling.instruments, payload.name) if handling is not None else None
    follows = item is not None and item.power_w > 0.0 and _close(item.power_w, case.mean_power_w)
    new = ThermalDissipationConfig(payload.name, node, None if follows else _rounded(case.mean_power_w),
                                   f"instrument:{payload.name}" if follows else "",
                                   old.profile if old is not None else None)
    if old is None:
        spacecraft.thermal.dissipations.append(new)
    else:
        spacecraft.thermal.dissipations[spacecraft.thermal.dissipations.index(old)] = new


_LABELS = {"instrument": "instrument", "heat": "heat source"}


def differences(scenario) -> list[str]:
    """One line for each instrument or heat source that has the name of a
    payload on its spacecraft, but other values. The planner's detector has
    no name, so it is not looked at."""
    found = []
    for payload in scenario.payloads.items if scenario.payloads is not None else []:
        carriers = [sc for sc in payload.carriers(scenario) if _has_part(sc, payload.name)]
        if not carriers:
            continue
        try:
            case = design.design_case(scenario, payload.name)
        except PayloadError:
            continue  # its page says why it gives nothing
        for spacecraft in carriers:
            follows = _heat_follows(spacecraft, payload.name)  # then the instrument says it already
            for state in states(scenario, payload.name, spacecraft.name, case):
                if state.differs and not state.problem and (state.part == "instrument" or state.part == "heat" and not follows):
                    found.append(f"{spacecraft.name}: the {_LABELS[state.part]} {payload.name!r} has {state.has}. The "
                                 f"payload of the same name gives {state.gives}.")
    return found


def _heat_follows(spacecraft, name: str) -> bool:
    """Whether the heat source ``name`` has the load of the instrument of that name."""
    item = _named(spacecraft.thermal.dissipations, name) if spacecraft.thermal is not None else None
    return item is not None and item.source == f"instrument:{name}"


def _has_part(spacecraft, name: str) -> bool:
    handling, thermal = spacecraft.data_handling, spacecraft.thermal
    return (handling is not None and _named(handling.instruments, name) is not None
            or thermal is not None and _named(thermal.dissipations, name) is not None)
