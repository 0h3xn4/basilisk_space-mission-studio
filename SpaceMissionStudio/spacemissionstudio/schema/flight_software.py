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
"""A spacecraft's own flight software chain and pointing modes
(``SpacecraftConfig.flight_software``; FSW review slice SW-22).

* ``chain``: modules of Basilisk's flight software library, and the user's
  own controller (:data:`DESIGNED`), that the run
  puts into the attitude chain of ``fsw_mode``, in this order. Each input
  reads the newest earlier message of its type, so the order is the whole
  wiring: the reference modules (:data:`REFERENCE`) change the reference
  attitude before the tracking error is taken, and the control modules
  (:data:`CONTROL`) follow it. Where the chain has no controller, the app's
  ``mrpFeedback`` with the spacecraft's control gains is it.
* ``modes`` and ``transitions``: further pointing modes and the conditions
  that switch between them. The spacecraft's own ``fsw_mode`` is the mode
  :data:`NOMINAL`, in force at the start.

Pure data and checks, no Basilisk import. ``engine.fsw_chain`` and
``engine.mode_manager`` build them.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from . import designed_controller
from .base import ScenarioValidationError

REFERENCE, CONTROL = "reference", "control"
NOMINAL = "nominal"
DESIGNED = "designedController"  # the user's own table (schema.designed_controller), a module of the app
ANY_MODE = "any"
MAX_MODULES, MAX_MODES, MAX_TRANSITIONS = 12, 12, 50
#: The pointing modes that write a reference attitude, which a reference module can change.
REFERENCE_FSW_MODES = ("inertial3D", "hillPoint", "velocityPoint", "attitudeTimeline")
#: The pointing modes that a further mode can have.
SWITCHED_FSW_MODES = ("inertial3D", "hillPoint", "velocityPoint", "sunSafePoint", "locationPointing")


@dataclass(frozen=True)
class ModuleParameter:
    """One value a chain module takes: ``name`` is the Basilisk module's own
    attribute. ``default`` None: ``from_inertia`` says that the app works it
    out from the inertia, else the user must give it."""

    name: str
    unit: str
    description: str
    size: int = 1
    default: float | tuple | None = None
    from_inertia: bool = False
    minimum: float | None = None
    above: float | None = None

    def problem(self, value) -> str:
        """Why ``value`` cannot be this parameter, or ""."""
        numbers = list(value) if isinstance(value, (list, tuple)) else [value]
        if len(numbers) != self.size or (self.size == 1) != (not isinstance(value, (list, tuple))):
            return f"must be {'one number' if self.size == 1 else f'{self.size} numbers'} [{self.unit}]"
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in numbers):
            return "must be finite numbers"
        if self.above is not None and min(numbers) <= self.above:
            return f"must be more than {self.above:g} {self.unit}"
        if self.minimum is not None and min(numbers) < self.minimum:
            return f"must be at least {self.minimum:g} {self.unit}"
        return ""


@dataclass(frozen=True)
class ChainModule:
    """One module of the catalogue: ``inputs`` and ``output`` are the message
    types that connect it."""

    kind: str
    stage: str
    title: str
    inputs: tuple[str, ...]
    output: str
    parameters: tuple[ModuleParameter, ...]


_REF, _GUID, _RATE, _TORQUE = "AttRefMsg", "AttGuidMsg", "RateCmdMsg", "CmdTorqueBodyMsg"
_KNOWN = ModuleParameter("knownTorquePntB_B", "N*m", "known outside torque in the body frame", 3, (0.0, 0.0, 0.0))
_MAX_RATE = ModuleParameter("omega_max", "rad/s", "largest rate the law asks for about an axis", 1, 0.0174532925199433,
                            above=0.0)

_CHAIN_MODULES = (
    ChainModule("eulerRotation", REFERENCE, "Turn the reference by yaw, pitch and roll, at constant angle rates",
                (_REF,), _REF,
                (ModuleParameter("angleSet", "rad", "yaw, pitch and roll (3-2-1) from the reference", 3,
                                 (0.0, 0.0, 0.0)),
                 ModuleParameter("angleRates", "rad/s", "their rates", 3, (0.0, 0.0, 0.0)))),
    ChainModule("mrpRotation", REFERENCE, "Turn the reference about a fixed axis, at a constant rate",
                (_REF,), _REF,
                (ModuleParameter("mrpSet", "-", "start rotation from the reference (MRP)", 3, (0.0, 0.0, 0.0)),
                 ModuleParameter("omega_RR0_R", "rad/s", "rate of the turn, in the turned frame", 3,
                                 (0.0, 0.0, 0.0)))),
    ChainModule("attRefCorrection", REFERENCE, "Point another body frame at the reference",
                (_REF,), _REF,
                (ModuleParameter("sigma_BcB", "-", "that frame from the body frame (MRP)", 3, (0.0, 0.0, 0.0)),)),
    ChainModule("mrpPD", CONTROL, "Attitude controller without an integral term", (_GUID,), _TORQUE,
                (ModuleParameter("K", "N*m", "attitude gain", from_inertia=True, minimum=0.0),
                 ModuleParameter("P", "N*m*s", "rate gain", from_inertia=True, minimum=0.0), _KNOWN)),
    ChainModule("mrpSteering", CONTROL, "Steering law: a rate command from the attitude error (MRP)",
                (_GUID,), _RATE,
                (ModuleParameter("K1", "rad/s", "gain on the error", 1, 0.05, minimum=0.0),
                 ModuleParameter("K3", "rad/s", "gain on the cube of the error", 1, 0.75, minimum=0.0), _MAX_RATE)),
    ChainModule("prvSteering", CONTROL, "Steering law: a rate command along the shortest turn", (_GUID,), _RATE,
                (ModuleParameter("K1", "1/s", "gain on the angle", 1, 0.0125, minimum=0.0),
                 ModuleParameter("K3", "1/s", "gain on the cube of the angle", 1, 0.0117, minimum=0.0), _MAX_RATE)),
    ChainModule("rateServoFullNonlinear", CONTROL, "Rate servo: a torque that follows the rate command",
                (_GUID, _RATE), _TORQUE,
                (ModuleParameter("P", "N*m*s", "rate gain", from_inertia=True, minimum=0.0),
                 ModuleParameter("Ki", "N*m", "integral gain (0 or less: off)", 1, -1.0),
                 ModuleParameter("integralLimit", "rad", "largest integral of the rate error", 1, 0.0, minimum=0.0),
                 _KNOWN)),
    ChainModule("lowPassFilterTorqueCommand", CONTROL, "Low-pass filter on the torque command",
                (_TORQUE,), _TORQUE, (ModuleParameter("wc", "rad/s", "cut-off frequency", above=0.0),)),
    ChainModule(DESIGNED, CONTROL, "Your own controller, from the table in Attitude", (_GUID,), _TORQUE, ()),
)
CHAIN_MODULES: dict[str, ChainModule] = {m.kind: m for m in _CHAIN_MODULES}
CHAIN_MODULE_KINDS = tuple(CHAIN_MODULES)


@dataclass(frozen=True)
class ModeSignal:
    """What a transition can look at, and what the spacecraft needs for it."""

    unit: str
    description: str
    needs: str = ""


MODE_SIGNALS: dict[str, ModeSignal] = {
    "pointing_error_deg": ModeSignal("deg", "angle from the attitude that the mode in force asks for"),
    "body_rate_deg_s": ModeSignal("deg/s", "the body's rate"),
    "wheel_speed_fraction": ModeSignal("-", "the fastest wheel's speed over its largest", "wheels"),
    "battery_fraction": ModeSignal("-", "the battery's charge over its capacity", "power"),
    "sunlight_fraction": ModeSignal("-", "the visible part of the Sun (0 in full shadow)", "sun"),
    "time_in_mode_s": ModeSignal("s", "time since the mode in force began"),
    "time_s": ModeSignal("s", "time since the start of the run"),
}
MODE_SIGNAL_NAMES = tuple(MODE_SIGNALS)
MODE_TESTS = ("above", "below")


@dataclass
class FswModuleConfig:
    """One module of the chain; ``params`` holds the values that differ from
    the catalogue's defaults."""

    module: str  # the module (CHAIN_MODULES)
    params: dict = field(default_factory=dict)  # its values by name; one left out has its default
    design: designed_controller.DesignedControllerConfig | None = None  # the table of a designedController

    def values(self, inertia_defaults: dict) -> dict:
        """Every parameter's value: the user's, else the default."""
        spec = CHAIN_MODULES[self.module]
        return {p.name: self.params.get(p.name, inertia_defaults[p.name] if p.from_inertia else p.default)
                for p in spec.parameters}

    def validate(self, where: str) -> None:
        if self.module not in CHAIN_MODULES:
            _refuse(where, f"module {self.module!r} must be one of {CHAIN_MODULE_KINDS}")
        spec = CHAIN_MODULES[self.module]
        known = {p.name: p for p in spec.parameters}
        for key, value in self.params.items():
            if key not in known:
                _refuse(where, f"{self.module} has no parameter {key!r}; it takes {', '.join(known)}")
            problem = known[key].problem(value)
            if problem:
                _refuse(where, f"{key} {problem}, got {value!r}")
        missing = [p.name for p in spec.parameters if p.default is None and not p.from_inertia
                   and p.name not in self.params]
        if missing:
            _refuse(where, f"{self.module} needs {missing[0]} [{known[missing[0]].unit}]")
        if (self.design is not None) != (self.module == DESIGNED):
            _refuse(where, f"{self.module} has no design" if self.design is not None else
                    f"{DESIGNED} needs its table: choose Your own design as the controller in Attitude")
        if self.design is not None:
            self.design.validate(f"{where}.design")


@dataclass
class FswModeConfig:
    """A further pointing mode: ``fsw_mode`` and ``fsw_params`` as the
    spacecraft's own."""

    name: str  # the mode's name, for the changes of mode
    fsw_mode: str  # the pointing mode
    fsw_params: dict = field(default_factory=dict)  # its settings, as the spacecraft's fsw_params

    def validate(self, where: str) -> None:
        if not self.name.strip():
            _refuse(where, "every mode needs a name")
        if self.name in (NOMINAL, ANY_MODE):
            _refuse(where, f"the name {self.name!r} is taken: {NOMINAL!r} is the spacecraft's own fsw_mode, and "
                           f"{ANY_MODE!r} stands for every mode")
        if self.fsw_mode not in SWITCHED_FSW_MODES:
            _refuse(where, f"fsw_mode {self.fsw_mode!r} must be one of {SWITCHED_FSW_MODES}")
        if self.fsw_params.get("use_css_estimation"):
            _refuse(where, "use_css_estimation works in the spacecraft's own fsw_mode only")
        if self.fsw_mode == "locationPointing" and (bool(self.fsw_params.get("target_ground_station"))
                                                    == bool(self.fsw_params.get("target_body"))):
            _refuse(where, "locationPointing needs exactly one of target_ground_station and target_body in fsw_params")


@dataclass
class ModeTransitionConfig:
    """Go to ``to_mode`` when ``signal`` has been ``test`` ``value`` for
    ``hold_s`` while ``from_mode`` is in force."""

    from_mode: str  # the mode in force before: "nominal" (the spacecraft's own), a mode's name or "any"
    to_mode: str  # the mode after: "nominal" or a mode's name
    signal: str  # what the change looks at (MODE_SIGNALS)
    test: str  # "above" or "below" the value
    value: float  # the limit, in the signal's unit
    hold_s: float = 0.0  # [s] how long the signal must stay past the limit

    def validate(self, where: str, modes: list[str]) -> None:
        if self.from_mode not in (ANY_MODE, *modes):
            _refuse(where, f"from_mode {self.from_mode!r} must be {ANY_MODE!r} or one of {modes}")
        if self.to_mode not in modes:
            _refuse(where, f"to_mode {self.to_mode!r} must be one of {modes}")
        if self.to_mode == self.from_mode:
            _refuse(where, f"it goes from {self.from_mode!r} to itself")
        if self.signal not in MODE_SIGNALS:
            _refuse(where, f"signal {self.signal!r} must be one of {MODE_SIGNAL_NAMES}")
        if self.test not in MODE_TESTS:
            _refuse(where, f"test {self.test!r} must be one of {MODE_TESTS}")
        for name in ("value", "hold_s"):
            number = getattr(self, name)
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
                _refuse(where, f"{name} must be a finite number")
        if self.hold_s < 0.0:
            _refuse(where, "hold_s must be 0 s or more")


@dataclass
class FlightSoftwareConfig:
    """A spacecraft's own chain and pointing modes (module docstring)."""

    chain: list = field(default_factory=list)  # list[FswModuleConfig], in the order they run
    modes: list = field(default_factory=list)  # list[FswModeConfig], beside the spacecraft's own fsw_mode
    transitions: list = field(default_factory=list)  # list[ModeTransitionConfig]; the first that applies is made

    @property
    def empty(self) -> bool:
        return not (self.chain or self.modes or self.transitions)

    def modules(self, stage: str) -> list:
        """The chain's modules of ``stage``, in order."""
        return [m for m in self.chain if CHAIN_MODULES[m.module].stage == stage]

    def mode_names(self) -> list[str]:
        return [NOMINAL, *(m.name for m in self.modes)]

    def validate(self, spacecraft) -> None:
        """Raises ``ScenarioValidationError`` naming the entry at fault."""
        where = f"{spacecraft.name}: flight_software"
        if spacecraft.fsw_mode is None or spacecraft.fsw_mode in ("spinStabilised", "momentumBias"):
            _refuse(where, f"it needs a pointing mode (fsw_mode), not {spacecraft.fsw_mode!r}: the chain follows "
                           "that mode's guidance")
        for name, limit in (("chain", MAX_MODULES), ("modes", MAX_MODES), ("transitions", MAX_TRANSITIONS)):
            if len(getattr(self, name)) > limit:
                _refuse(where, f"{name} has more than {limit} entries")
        for index, module in enumerate(self.chain):
            module.validate(f"{where}.chain[{index}]")
        if sum(module.module == DESIGNED for module in self.chain) > 1:
            _refuse(f"{where}.chain", f"it has more than one {DESIGNED}")
        problem = chain_problem(self.chain, spacecraft.fsw_mode)
        if problem:
            _refuse(f"{where}.chain", problem)
        for index, mode in enumerate(self.modes):
            mode.validate(f"{where}.modes[{index}]")
        names = self.mode_names()
        if len(set(names)) < len(names):
            _refuse(f"{where}.modes", f"the names must differ, got {names[1:]}")
        for index, transition in enumerate(self.transitions):
            at = f"{where}.transitions[{index}]"
            transition.validate(at, names)
            problem = _missing_device(MODE_SIGNALS[transition.signal].needs, spacecraft)
            if problem:
                _refuse(at, f"{transition.signal} needs {problem}")
        unreachable = [n for n in names[1:] if n not in {t.to_mode for t in self.transitions}]
        if unreachable:
            _refuse(f"{where}.modes", f"no transition goes to {unreachable[0]!r}")


def _refuse(where: str, reason: str) -> None:
    raise ScenarioValidationError(f"{where}: {reason}")


def _missing_device(needs: str, spacecraft) -> str:
    if needs == "wheels" and not any(a.kind == "reaction_wheel" for a in spacecraft.actuators):
        return "reaction wheels"
    if needs == "power" and spacecraft.power is None:
        return "the power section, with its battery"
    return ""


def chain_labels(chain: list) -> list[str]:
    """Each module's name in the pipeline and the export: its kind, with
    ``_2`` for the second of a kind."""
    kinds = [m.module for m in chain]
    return [kind if kinds[:index].count(kind) == 0 else f"{kind}_{kinds[:index].count(kind) + 1}"
            for index, kind in enumerate(kinds)]


def validate_spacecraft(sc) -> None:
    """Check ``sc``'s section, when it has one."""
    if sc.flight_software is not None:
        sc.flight_software.validate(sc)


def series_names(spacecraft: str, section: FlightSoftwareConfig | None) -> list[str]:
    """The series that a run of the further pointing modes records."""
    if section is None or not section.modes:
        return []
    return [f"{spacecraft}.pointing_modes.mode", f"{spacecraft}.pointing_modes.pointing_error_deg"]


def torque_label(section) -> str:
    """The name of the chain module that writes the torque command, or ""
    when the app's ``mrpFeedback`` does."""
    labels = chain_labels(section.chain) if section is not None else []
    return next((label for label, module in reversed(list(zip(labels, section.chain if labels else [])))
                 if CHAIN_MODULES[module.module].output == _TORQUE), "")


def chain_problem(chain: list, fsw_mode: str) -> str:
    """Why the modules of ``chain`` cannot be connected, or "". Every input
    needs an earlier message of its type, and every output a reader."""
    labels = chain_labels(chain)
    stages = [CHAIN_MODULES[m.module].stage for m in chain]
    if REFERENCE in stages and fsw_mode not in REFERENCE_FSW_MODES:
        name = labels[stages.index(REFERENCE)]
        return (f"{name} changes a reference attitude, and fsw_mode {fsw_mode!r} writes none; it works with "
                f"{', '.join(REFERENCE_FSW_MODES)}")
    first_control = stages.index(CONTROL) if CONTROL in stages else len(stages)
    if REFERENCE in stages[first_control:]:
        late = labels[stages.index(REFERENCE, first_control)]
        return f"{late} changes the reference attitude, so it goes before the control modules"
    unread: dict[str, str] = {}  # message type -> the module whose output nothing has read yet
    for label, module in list(zip(labels, chain))[first_control:]:
        spec = CHAIN_MODULES[module.module]
        if _RATE in spec.inputs and _RATE not in unread:
            return f"{label} needs a rate command: put mrpSteering or prvSteering before it"
        for message_type in spec.inputs:
            unread.pop(message_type, None)
        if spec.output in unread:
            return f"nothing reads the {spec.output} of {unread[spec.output]}: {label} replaces it"
        unread[spec.output] = label
    if _RATE in unread:
        return f"nothing reads the rate command of {unread[_RATE]}: put rateServoFullNonlinear after it"
    return ""


def reference_problems(scenario, spacecraft) -> list[str]:
    """What the section needs from the whole scenario: the stations and
    bodies that its modes point at, the Sun, and a filter's step."""
    section = spacecraft.flight_software
    if section is None:
        return []
    where = f"{spacecraft.name}: flight_software"
    stations = [gs.name for gs in scenario.ground_stations]
    tracked = {scenario.gravity.central_body, *scenario.gravity.third_body_perturbers}
    problems = []
    for mode in section.modes:
        at = f"{where}.modes {mode.name!r}"
        station, body = mode.fsw_params.get("target_ground_station"), mode.fsw_params.get("target_body")
        if mode.fsw_mode == "locationPointing" and station and station not in stations:
            problems.append(f"{at}: target_ground_station {station!r} is not one of this scenario's ground_stations "
                            f"{stations}")
        if mode.fsw_mode == "locationPointing" and body and body not in tracked:
            problems.append(f"{at}: target_body {body!r} must be gravity.central_body or one of "
                            f"gravity.third_body_perturbers, got {sorted(tracked)}")
        if mode.fsw_mode == "sunSafePoint" and "sun" not in tracked:
            problems.append(f"{at}: sunSafePoint needs 'sun' in gravity.third_body_perturbers")
    if any(t.signal == "sunlight_fraction" for t in section.transitions) and (
            "sun" not in tracked or scenario.gravity.central_body == "sun"):
        problems.append(f"{where}.transitions: sunlight_fraction needs 'sun' in gravity.third_body_perturbers, and "
                        "another central body")
    step = scenario.sim_settings.fsw_rate_s()  # [s]
    for index, module in enumerate(section.chain):
        if module.module == "lowPassFilterTorqueCommand" and float(module.params["wc"]) * step >= math.pi:
            problems.append(f"{where}.chain[{index}]: wc {float(module.params['wc']):g} rad/s must be less than "
                            f"{math.pi / step:g} rad/s, half the flight software's rate (its step is {step:g} s)")
    return problems


def from_dict(data, where: str, record, records, fields_of) -> FlightSoftwareConfig | None:
    """The section read from JSON, with the scenario reader's helpers."""
    if data is None:
        return None
    data = fields_of(data, where)
    for name, cls in (("chain", FswModuleConfig), ("modes", FswModeConfig), ("transitions", ModeTransitionConfig)):
        data[name] = records(cls, data.get(name, []), f"{where}.{name}")
    for index, module in enumerate(data["chain"]):
        module.design = designed_controller.from_dict(module.design, f"{where}.chain[{index}].design", record, records,
                                                      fields_of)
    return record(FlightSoftwareConfig, data, where)


def compact(section: dict) -> dict:
    """The section as saved: its lists that have entries, and each module's
    parameters only when set."""
    out = {name: section[name] for name in ("chain", "modes", "transitions") if section.get(name)}
    if "chain" in out:
        out["chain"] = [{k: designed_controller.compact(v) if k == "design" else v for k, v in module.items()
                         if k == "module" or v} for module in out["chain"]]
    return out


def as_dict(section: FlightSoftwareConfig | None) -> dict | None:
    return compact(asdict(section)) if section is not None and not section.empty else None
