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
"""The controller test: a spacecraft turns by an angle and settles, with its
own attitude controller and with the others of the list
(``schema.attitude_controllers``), on the full simulation (decision CTL-3).

**One run.** The scenario runs again, shortened. The spacecraft starts
turned away from the attitude that its pointing mode asks for, by the angle
and about the body axis asked for, at the reference's own rate. Everything
else is as in the scenario: actuators and their limits, wheels, sensor
errors, disturbances, the flight software's step. Left out, because they
would change the target or the controller within the test: the mission
sequence, further pointing modes, the entries of an attitude timeline after
the first, and a detumble (it ends at once).

The start attitude comes from a first run of two steps, which gives the
reference at the start of the scenario, so the test works for each pointing
mode. A mode that points one axis leaves the turn about that axis free;
:attr:`ControllerRun.start_deg` is the error that the controller had.

**What is measured** (:func:`measure`), from the attitude error that the
controller reads at each of its steps:

* the settling time: the last time at which the error is above the band. An
  error that leaves the band in the last tenth of the run has not settled;
* the overshoot: how far the error passes through zero along its first
  direction, as a part of the first error;
* the final error: the largest over the last tenth of the run;
* the largest torque command, body rate and wheel speed.

Basilisk's own recorders keep these; no Python code runs in a step. The runs
of a comparison have the same length and start. No GUI. Basilisk is needed
for :func:`controller_test` only.

``programs`` names firmware projects of the scenario that are the
spacecraft's attitude flight software or its control law in C (decision
CTL-10). Each is built for the test's own scenario and flies the same turn
in its own process (``sil.runner``).
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np

from ..engine import control_gains
from ..engine.attitude import dcm_to_mrp, mrp_to_dcm_one
from ..schema import attitude_controllers as controllers
from ..schema import firmware as firmware_schema
from ..schema.flight_software import FlightSoftwareConfig, FswModuleConfig
from .control_margins import Cancelled, ControlMarginsError, controlled_spacecraft, prepare

#: The body axes a turn can be about.
AXES = {"all": (1.0, 1.0, 1.0), "x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}
DEFAULT_TURN_DEG, MIN_TURN_DEG, MAX_TURN_DEG = 30.0, 0.1, 175.0  # [deg]; an MRP is not defined at 360, nor small at 180
DEFAULT_BAND_DEG = 1.0  # [deg]
#: The automatic length: this many settling times of the small-angle loop, after the turn at the largest rate.
SETTLING_TIMES = 1.5  # [-]
MIN_STEPS = 50  # [-] of the flight software, in each run
FINAL_FRACTION = 0.1  # [-] the last part of the run, for the final error
MAX_RECORD_POINTS = 500  # [-] of each response in the record
RPM_PER_RAD_S = 60.0 / (2.0 * math.pi)


class ControllerTestError(Exception):
    """The test cannot run for this spacecraft or these values."""


@dataclass(frozen=True)
class Candidate:
    """A controller to test: ``section`` is the spacecraft's
    ``flight_software`` with it."""

    label: str
    code: str
    section: FlightSoftwareConfig | None
    current: bool = False  # the spacecraft's own
    project: object | None = None  # schema.firmware.FirmwareProject: the user's program, which flies in its place


@dataclass
class ControllerRun:
    """What one controller did. The figures are None where the run failed
    or the error never came into the band."""

    label: str
    code: str
    current: bool
    time_s: np.ndarray = field(default_factory=lambda: np.zeros(0))  # [s]
    error_deg: np.ndarray = field(default_factory=lambda: np.zeros(0))  # [deg] at time_s
    start_deg: float | None = None
    settling_s: float | None = None
    overshoot: float | None = None  # [-] of the first error
    final_deg: float | None = None
    peak_torque_n_m: float | None = None
    peak_rate_deg_s: float | None = None
    peak_wheel_rpm: float | None = None
    predicted_delay_margin_s: float | None = None
    failure: str = ""
    program: bool = False  # the user's program flew

    @property
    def outcome(self) -> str:
        if self.failure:
            return "Failed"
        return "Settled" if self.settling_s is not None else "Not settled"

    def row(self) -> list[str]:
        """The run as a row of :data:`HEADERS`."""
        def text(value, digits=".3g", factor=1.0):
            return "" if value is None else format(value * factor, digits)

        return [self.label, self.outcome, text(self.settling_s, ".4g"), text(self.overshoot, factor=100.0),
                text(self.final_deg), text(self.peak_torque_n_m), text(self.peak_rate_deg_s),
                text(self.peak_wheel_rpm, ".4g"), text(self.predicted_delay_margin_s)]


HEADERS = ("Controller", "Result", "Settling [s]", "Overshoot [%]", "Final error [deg]", "Peak torque [N*m]",
           "Peak rate [deg/s]", "Wheel speed [rpm]", "Delay margin [s]")


@dataclass
class ControllerTest:
    """The test of one spacecraft."""

    spacecraft: str
    turn_deg: float
    axis: str
    band_deg: float
    duration_s: float
    step_s: float  # [s] the flight software's
    runs: list = field(default_factory=list)  # list[ControllerRun], the spacecraft's own controller first
    notes: list = field(default_factory=list)

    def to_record(self) -> dict:
        """A plain dict (for JSON)."""
        return {"spacecraft": self.spacecraft, "turn_deg": self.turn_deg, "axis": self.axis,
                "band_deg": self.band_deg, "duration_s": self.duration_s, "step_s": self.step_s,
                "runs": [_run_record(run) for run in self.runs], "notes": list(self.notes)}


def _run_record(run: ControllerRun) -> dict:
    stride = max(1, math.ceil(len(run.time_s) / MAX_RECORD_POINTS))
    finite = np.isfinite(run.error_deg[::stride])
    return {"controller": run.code, "title": run.label, "current": run.current, "outcome": run.outcome,
            "program": run.program, "start_deg": run.start_deg, "settling_s": run.settling_s, "overshoot": run.overshoot,
            "final_deg": run.final_deg, "peak_torque_n_m": run.peak_torque_n_m,
            "peak_rate_deg_s": run.peak_rate_deg_s, "peak_wheel_rpm": run.peak_wheel_rpm,
            "predicted_delay_margin_s": run.predicted_delay_margin_s, "failure": run.failure,
            "time_s": run.time_s[::stride][finite].tolist(), "error_deg": run.error_deg[::stride][finite].tolist()}


def testable_spacecraft(scenario) -> list[str]:
    """The spacecraft whose attitude controller the test can run: those of
    the control margins, without the modes that have a law of their own."""
    own_law = {sc.name for sc in scenario.spacecraft if sc.fsw_mode in controllers.MODES_WITH_OWN_CONTROLLER}
    return [name for name in controlled_spacecraft(scenario) if name not in own_law]


def candidates(scenario, name: str, codes: list[str] | None = None) -> list[Candidate]:
    """The spacecraft's own controller, then those of ``codes`` (None: all
    of the list) that differ from it, with their default values and no
    filter. ``mrpPD`` has the spacecraft's own K and P."""
    sc = _spacecraft(scenario, name)
    now = controllers.chosen(sc.flight_software)
    found = [Candidate(f"{now.short} (yours)", now.code, sc.flight_software, True)]
    if sc.fsw_mode is None:  # comms pointing alone: a chain needs a pointing mode
        return found
    for controller in controllers.COMPARED:
        if controller.code == now.code or (codes is not None and controller.code not in codes):
            continue
        new = controllers.new(controller.code)
        if controller.code == "mrpPD":
            gains = {key: sc.control_params[key] for key in ("K", "P") if key in sc.control_params}
            new.modules = [FswModuleConfig("mrpPD", gains)]
        found.append(Candidate(controller.short, controller.code,
                               controllers.with_controller(sc.flight_software, new)))
    return found


def programs_of(scenario, name: str) -> list:
    """The firmware projects that can fly spacecraft ``name``'s attitude:
    its flight software, or its control law in C."""
    section = getattr(scenario, "firmware", None)
    return [p for p in (section.projects if section is not None else []) if p.is_attitude() and p.spacecraft == name]


def _program_candidates(scenario, name: str, programs) -> list[Candidate]:
    known = {project.id: project for project in programs_of(scenario, name)}
    unknown = [each for each in programs if each not in known]
    if unknown:
        raise ControllerTestError(f"no firmware project {unknown[0]!r} flies the attitude of {name}: it has "
                                  f"{', '.join(known) or 'none'}")
    section = _spacecraft(scenario, name).flight_software
    return [Candidate(known[each].name, each, section, project=known[each]) for each in programs]


def _spacecraft(scenario, name: str):
    if name not in testable_spacecraft(scenario):
        raise ControllerTestError(f"{name}: no attitude controller to test (it needs a pointing mode other than spin-"
                                  "stabilised and momentum bias, in a full-attitude scenario)")
    return next(sc for sc in scenario.spacecraft if sc.name == name)


def prepared(scenario, name: str, candidate: Candidate):
    """``analyses.control_margins``' read-out of the loop of ``candidate``,
    or None where it has none (gains that do not settle)."""
    copied = copy.copy(scenario)
    copied.spacecraft = [_with(sc, candidate) if sc.name == name else sc for sc in scenario.spacecraft]
    try:
        return prepare(copied, name)
    except ControlMarginsError:
        return None


def _with(sc, candidate: Candidate):
    changed = copy.copy(sc)
    changed.flight_software = candidate.section
    return changed


def automatic_duration_s(scenario, name: str, tested: list[Candidate], turn_deg: float) -> float:
    """[s] A length in which each of ``tested`` should settle: the turn at a
    steering law's largest rate, then :data:`SETTLING_TIMES` settling times
    of the slowest axis."""
    sc = _spacecraft(scenario, name)
    longest = MIN_STEPS * scenario.sim_settings.fsw_rate_s()  # [s]
    for candidate in tested:
        loop = prepared(scenario, name, candidate)
        if loop is None:
            continue
        settling = max(r.settling_time_s for r in loop.responses)  # [s]
        limit = control_gains.chain_rate_limit_rad_s(_with(sc, candidate))  # [rad/s]
        turn = math.radians(turn_deg) / limit if limit else 0.0  # [s]
        longest = max(longest, turn + SETTLING_TIMES * settling)
    return longest


def _test_scenario(scenario, name: str, candidate: Candidate, duration_s: float):
    """A copy of ``scenario`` for one run (module docstring)."""
    copied = copy.deepcopy(scenario)
    copied.sim_settings.duration_days = duration_s / 86400.0
    firmware_schema.cut_to_duration(copied)
    copied.sim_settings.record_interval_s = 0.0  # every step
    copied.mission_sequence = []
    sc = next(s for s in copied.spacecraft if s.name == name)
    section = copy.deepcopy(candidate.section)
    if section is not None:
        section.modes, section.transitions = [], []
        section = None if section.empty else section
    sc.flight_software = section
    if sc.fsw_mode == "attitudeTimeline":
        sc.attitude_timeline = [e for e in sc.attitude_timeline if e.start == "time" and e.time_s == 0.0][:1]
    if sc.detumble is not None:  # it is over at the first step
        sc.detumble.until_rate_deg_s, sc.detumble.hold_s = 1.0e3, 0.0
    return copied


def _fly(scenario, name: str, run: Callable | None):
    """``(sigma_BR, omega_RN_B, times [s], results, failure)`` of a run."""
    from ..engine.service import SimulationService

    service = SimulationService(scenario, record_guidance=(name,))
    service.build_summary_level = 10  # logging.DEBUG: a build summary per run would fill Run > Log
    failure, results = "", None
    try:
        results = (run or SimulationService.run)(service)
    except Exception as exc:  # noqa: BLE001 -- an unstable loop may end the run any way; that is a result
        failure = f"the run stopped: {exc}"
    handle = service.spacecraft_handles.get(name)
    recorder = getattr(handle, "guidance_recorder", None)
    if recorder is None:
        if failure:
            return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0), None, failure
        raise ControllerTestError(f"{name}: the run built no attitude controller to test")
    return (np.asarray(recorder.sigma_BR, dtype=float).reshape(-1, 3),
            np.asarray(recorder.omega_RN_B, dtype=float).reshape(-1, 3),
            np.asarray(recorder.times(), dtype=float) * 1.0e-9, results, failure)


def _fly_program(scenario, name: str, project, scenario_path, run_build_commands: bool,
                 should_cancel: Callable[[], bool] | None):
    """As :func:`_fly`, with the program of ``project`` in the place of the
    flight software; the last value also has the largest torque [N*m], or
    None where the simulation does not have it."""
    from ..fil import attitude
    from ..fil.build import BuildError
    from ..fil.compilers import Cancelled as BuildCancelled
    from ..fil.compilers import find_compilers
    from ..fil.project import ProjectError, builds_root
    from ..sil.contract import SilError
    from ..sil.runner import SilCancelled, SilLoop, SilOptions

    none = (np.zeros((0, 3)), np.zeros(0))
    finding = find_compilers()
    if finding.selected is None:
        return *none, None, f"{finding.summary} See Settings › Firmware.", None
    try:
        capture = attitude.ports(scenario, name)
        built = attitude.build_attitude(scenario, project, scenario_path, finding.selected, capture=capture,
                                        root=builds_root(project, scenario_path).with_name("controller-test"),
                                        cancelled=should_cancel, run_commands=run_build_commands)
    except BuildCancelled:
        raise Cancelled() from None
    except (ProjectError, BuildError, OSError) as exc:
        return *none, None, f"it was not built: {exc}", None
    if not built.succeeded:
        return *none, None, f"it did not build: {built.error}", None
    failure, results, recorder, handle = "", None, None, None
    try:
        loop = SilLoop(scenario, name, SilOptions(str(built.programs[attitude.program_of(project)])))
        service = loop.service(record_guidance=(name,))
        service.build_summary_level = 10  # logging.DEBUG, as in _fly
        service.build(initialize=False)
        handle = service.spacecraft_handles[name]
        recorder = handle.guidance_recorder
        loop.built(service)
        results, _report = loop.fly(service, should_cancel=should_cancel)
    except SilCancelled:
        raise Cancelled() from None
    except SilError as exc:
        failure = f"the run stopped: {exc}"
    if recorder is None:
        return *none, results, failure, None
    commanded = any(port.message_type == "CmdTorqueBody" for port in capture.outputs)
    peak = None if commanded or results is None else _wheel_torque_peak(scenario, name, handle)
    return (np.asarray(recorder.sigma_BR, dtype=float).reshape(-1, 3),
            np.asarray(recorder.times(), dtype=float) * 1.0e-9, results, failure, math.nan if commanded else peak)


def _wheel_torque_peak(scenario, name: str, handle) -> float | None:
    """[N*m] The largest torque on the body that the wheels' commands ask for."""
    recorder = handle.wheel_command_recorder
    wheels = [a for a in _spacecraft(scenario, name).actuators if a.kind == "reaction_wheel"]
    if recorder is None or not wheels:
        return None
    axes = np.array([np.asarray(w.params["gsHat_B"], dtype=float) for w in wheels])
    axes /= np.linalg.norm(axes, axis=1)[:, None]
    torque = np.asarray(recorder.motorTorque, dtype=float)[:, :len(wheels)] @ axes
    return float(np.linalg.norm(torque, axis=1).max()) if len(torque) and np.all(np.isfinite(torque)) else None


def start_state(sigma_bn, sigma_br, omega_rn_b, turn_deg: float, axis: str) -> tuple[list, list]:
    """``(sigma_BN, omega_BN_B [rad/s])`` of a body turned by ``turn_deg``
    about its ``axis`` from the reference that a body at ``sigma_bn`` sees at
    ``sigma_br``, with the reference's rate ``omega_rn_b`` (in that body)."""
    was = mrp_to_dcm_one(sigma_bn)  # [BN]
    reference = mrp_to_dcm_one(sigma_br).T @ was  # [RN]
    direction = np.array(AXES[axis]) / np.linalg.norm(AXES[axis])
    turned = mrp_to_dcm_one(direction * math.tan(math.radians(turn_deg) / 4.0)) @ reference  # [B'N]
    omega = turned @ was.T @ np.asarray(omega_rn_b, dtype=float)  # [rad/s]
    return dcm_to_mrp(turned).tolist(), omega.tolist()


def error_vectors_deg(sigma_br: np.ndarray) -> np.ndarray:
    """[deg] The rotation vector of each MRP row, the shorter way round."""
    sigma = np.asarray(sigma_br, dtype=float)
    norm = np.linalg.norm(sigma, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        inside = np.where((norm > 1.0)[:, None], -sigma / (norm**2)[:, None], sigma)
        length = np.linalg.norm(inside, axis=1)
        scale = np.where(length > 0.0, 4.0 * np.arctan(length) / np.where(length > 0.0, length, 1.0), 4.0)
    return np.degrees(inside * scale[:, None])


def measure(run: ControllerRun, sigma_br: np.ndarray, time_s: np.ndarray, band_deg: float) -> None:
    """Fill ``run``'s error and what is read from it (module docstring)."""
    vectors = error_vectors_deg(sigma_br)
    error = np.linalg.norm(vectors, axis=1)
    run.time_s, run.error_deg = np.asarray(time_s, dtype=float), error
    if not len(error):
        run.failure = run.failure or "no attitude error was recorded"
        return
    if not np.all(np.isfinite(error)):
        run.failure = run.failure or "the attitude error became infinite or not a number"
        return
    run.start_deg = float(error[0])
    if run.start_deg > 0.0:
        along = vectors @ vectors[0] / run.start_deg  # [deg] along the first error
        run.overshoot = max(0.0, float(-along.min()) / run.start_deg)
    last = error[time_s >= time_s[-1] - FINAL_FRACTION * (time_s[-1] - time_s[0])]
    run.final_deg = float(last.max())
    if run.final_deg <= band_deg:
        outside = np.flatnonzero(error > band_deg)
        run.settling_s = float(time_s[outside[-1] + 1] - time_s[0]) if len(outside) else 0.0


def _peaks(run: ControllerRun, results, name: str) -> None:
    def largest(suffix: str, norm: bool) -> float | None:
        series = results.series.get(f"{name}.{suffix}")
        if series is None or not series.data.size:
            return None
        values = np.linalg.norm(series.data, axis=1) if norm else np.abs(series.data)
        return float(values.max()) if np.all(np.isfinite(values)) else None

    run.peak_torque_n_m = largest("control_torque", True)
    rate, wheel = largest("body_rate_omega_BN_B", True), largest("rw_speeds", False)
    run.peak_rate_deg_s = None if rate is None else math.degrees(rate)
    run.peak_wheel_rpm = None if wheel is None else wheel * RPM_PER_RAD_S


def controller_test(scenario, name: str, turn_deg: float = DEFAULT_TURN_DEG, axis: str = "all",
                    band_deg: float = DEFAULT_BAND_DEG, duration_s: float | None = None,
                    codes: list[str] | None = None, progress: Callable[[str, int, int], None] | None = None,
                    cancelled: Callable[[], bool] | None = None, run: Callable | None = None,
                    programs: list[str] | tuple = (), scenario_path=None,
                    run_build_commands: bool = False) -> ControllerTest:
    """:class:`ControllerTest` of spacecraft ``name``: its own controller and
    those of ``codes`` (None: all of the list, []: only its own), then the
    firmware projects whose ids ``programs`` has (``scenario_path``: the
    scenario's file, from which their source folders count;
    ``run_build_commands``: the user agreed to a project's own build commands).
    ``progress(text, runs done, runs)`` before each run; ``cancelled()``
    before each, raising ``Cancelled`` when it returns True. ``run(service)``
    replaces ``service.run()`` (tests)."""
    _check(turn_deg, axis, band_deg, duration_s, codes)
    tested = candidates(scenario, name, codes) + _program_candidates(scenario, name, programs)
    length = automatic_duration_s(scenario, name, tested, turn_deg) if duration_s is None else float(duration_s)
    step = scenario.sim_settings.fsw_rate_s()  # [s]
    result = ControllerTest(name, float(turn_deg), axis, float(band_deg), length, step)

    def begin(text: str, done: int) -> None:
        if cancelled is not None and cancelled():
            raise Cancelled()
        if progress is not None:
            progress(text, done, len(tested) + 1)

    begin("the attitude to start from", 0)
    first = _test_scenario(scenario, name, tested[0], 2.0 * step)
    sc = next(s for s in first.spacecraft if s.name == name)
    sc.navigation_error = None  # the reference as it is, not as the sensors see it
    sigma, omega, _times, _results, failure = _fly(first, name, run)
    if not len(sigma) or not np.all(np.isfinite(sigma[0])):
        raise ControllerTestError(f"{name}: the reference attitude at the start is not known: "
                                  f"{failure or 'it is not a number'}")
    start, rate = start_state(sc.sigma_bn_init, sigma[0], omega[0], turn_deg, axis)
    for index, candidate in enumerate(tested):
        begin(candidate.label, index + 1)
        flown = _test_scenario(scenario, name, candidate, length)
        craft = next(s for s in flown.spacecraft if s.name == name)
        craft.sigma_bn_init, craft.omega_bn_b_init_rad_s = start, rate
        done = ControllerRun(candidate.label, candidate.code, candidate.current, program=candidate.project is not None)
        torque: float | None = math.nan  # [N*m] NaN: the results have it
        if done.program:
            sigma, times, results, done.failure, torque = _fly_program(flown, name, candidate.project, scenario_path,
                                                                       run_build_commands, cancelled)
        else:
            sigma, _omega, times, results, done.failure = _fly(flown, name, run)
        measure(done, sigma, times, band_deg)
        if results is not None and not done.failure:
            _peaks(done, results, name)
            if torque is None or not math.isnan(torque):
                done.peak_torque_n_m = torque
        loop = prepared(scenario, name, candidate) if not done.program else None
        done.predicted_delay_margin_s = loop.predicted_delay_margin_s if loop is not None else None
        result.runs.append(done)
    result.notes = _notes(result)
    return result


def _check(turn_deg: float, axis: str, band_deg: float, duration_s: float | None, codes: list[str] | None) -> None:
    if not MIN_TURN_DEG <= turn_deg <= MAX_TURN_DEG:
        raise ControllerTestError(f"the turn must be between {MIN_TURN_DEG:g} and {MAX_TURN_DEG:g} deg")
    if axis not in AXES:
        raise ControllerTestError(f"the axis must be one of {', '.join(AXES)}")
    if not 0.0 < band_deg < turn_deg:
        raise ControllerTestError("the settled band must be more than 0 deg and less than the turn")
    if duration_s is not None and not (math.isfinite(duration_s) and duration_s > 0.0):
        raise ControllerTestError("the length of a run must be more than 0 s")
    known = [controller.code for controller in controllers.COMPARED]
    unknown = [code for code in codes or [] if code not in known]
    if unknown:
        raise ControllerTestError(f"no controller {unknown[0]!r}: it must be one of {', '.join(known)}")


def _notes(result: ControllerTest) -> list[str]:
    notes = [f"{run.label}: {run.failure}" for run in result.runs if run.failure]
    flown = [run for run in result.runs if run.start_deg is not None]
    if flown and flown[0].start_deg < 0.5 * result.turn_deg:
        notes.append(f"The error at the start was {flown[0].start_deg:.3g} deg, not {result.turn_deg:g} deg: the pointing "
                     "mode leaves a turn about its own axis free. Test the turn about another axis.")
    late = [run.label for run in flown if run.settling_s is None and not run.failure]
    if late:
        who = "no controller" if len(late) == len(flown) else "; ".join(late)
        notes.append(f"Not within {result.band_deg:g} deg at the end of {result.duration_s:.4g} s: {who}. "
                     "Give a longer run or a wider band (the sensors' errors count too), or look at the gains and at "
                     "the actuators' limits.")
    if any(run.program for run in result.runs):
        notes.append("A program of yours has no calculated delay margin, because the app does not know its law.")
    if any(not run.program and not run.current for run in result.runs):
        notes.append("The controllers beside your own have their default values, so this shows how they behave, not "
                     "which one is best. Tune one before you compare.")
    return notes


#: The model page of the controllers, named in the record.
MODEL_PAGE = "docs/models/flight-software-and-navigation.md"


def record(result: ControllerTest, scenario) -> dict:
    """The analysis record of ``result`` (kind ``controller_test``), as the
    command line's ``--out`` and the page's Save write it."""
    from ..engine.analysis_records import _provenance

    return {"kind": "controller_test", "spacecraft": result.spacecraft, "model": {"page": MODEL_PAGE},
            "results": result.to_record(), "provenance": _provenance(scenario, {})}
