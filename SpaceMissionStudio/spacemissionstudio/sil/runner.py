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

"""Runs a spacecraft's flight software as an external program,
software-in-the-loop, against the Basilisk dynamics (SRS-F-19).

The scenario runs as it always does (results, plots), with three
additions:

* **The bridge**, a SysModel added right after the spacecraft's last
  flight-software module (:class:`_BridgeSimulation` adds it as the
  service builds the task, so it runs at that module's priority, next in
  order). Each step it reads the inputs as the modules read them, sends
  them to the program, waits for its outputs, compares them with what the
  modules just wrote, and writes the program's actuator commands into
  the modules' output messages, which the actuators read.
* **The reset tap**, last in the task, which keeps the inputs as they
  stand once every model has reset (the program's RESET).
* **The comparison** (:mod:`.report`).

The spacecraft's own modules keep running: they are the reference, and
they see the same inputs as the program. The program flies the
spacecraft through its commands. The same-step latency holds because
:func:`..fsw_export.capture.read_graph` refuses a chain where any model
between the first and the last module would see a difference.
"""

from __future__ import annotations

import copy
import ctypes
import os
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from collections.abc import Callable

from ..hashing import file_sha256  # sil.runner.file_sha256, as callers import it
from .. import output_provenance
from .contract import CONTRACT_VERSION, SESSION_VARIABLE, UNKNOWN_DIGEST, PortSpec, SilError
from .report import Comparator, SilFailure, SilReport, payload_values, timing_histogram, timing_summary
from .session import Expected, SimulationSide, Timeouts
from .debug import read_log, without_debug
from .commands import CommandPlan, event_rows
from .faults import schedule_for
from .pacing import Pacer
from .guidance import GuidanceTap
from .program import is_python, program_command
from .trace import NoRecorder, recorder, with_trace_log
from .transport import Listener, PipeLink

_LOG_TAIL = 4000  # characters of the program's output kept in the report


@dataclass
class SilOptions:
    binary: str
    timeouts: Timeouts = field(default_factory=Timeouts)
    transport: str = "auto"  # "auto", "unix", "tcp" or "pipe" (slice FIL-06: exports with fsw_transport_pipe.c)
    expected_sha256: str | None = None  # what the user agreed to run; checked again before launch
    # Debug mode (FSW-UX-16): no handshake or step time limit and no deadline (``timeouts`` is not used),
    # and the program's process id and an attach command are given to ``on_started``.
    debug: bool = False
    # A command the program is started through, such as ["gdb", "--args"] or ["valgrind"]; implies debug
    # mode. The wrapper gets this process's terminal (stdin and output), so its output is not kept.
    wrapper: list[str] = field(default_factory=list)
    # Where the program's whole output is written and kept; None: a temporary file, kept only when the run
    # fails (its path is in SilFailure.log_path).
    log_path: str | None = None
    # Stop at the first step whose |residual| (in that signal's own unit) is over this (review FSW-UX-15, slice
    # SW-15): a long run that went wrong early ends there, as a failed run with that step's inputs. None: never.
    stop_above: float | None = None
    # Record the run's traces, report and output into this folder (review FSW-UX-11, slice SW-08; sil.trace).
    # None: not recorded.
    trace_dir: str | None = None
    # Python test files (slice SW-13, sil.testing) the caller runs on the finished run: run_sil does not read
    # them. The app's SIL form sets them once the user has agreed that their code may run.
    test_files: tuple[str, ...] = ()
    # Real-time pacing (idea I42-23, sil.pacing): 1 holds each step to the host's clock, 2 twice as fast.
    # None: as fast as the program answers.
    pace: float | None = None

    @property
    def debugging(self) -> bool:
        return self.debug or bool(self.wrapper)


@dataclass(frozen=True)
class LiveState:
    """What a SIL run has shown so far, for the live panel (review
    FSW-UX-15, slice SW-15): the steps answered, the simulation time, the
    largest |residual| so far with its signal, time and unit, the limit of
    "stop above", and the sampled residuals and commands
    (:meth:`.report.Comparator.live_result`)."""

    spacecraft: str
    steps: int
    expected_steps: int
    time_s: float  # [s]
    worst: float
    worst_signal: str
    worst_time_s: float  # [s]
    worst_unit: str
    dropped_steps: int
    stop_above: float | None
    result: object  # engine.results.ResultSet


@dataclass
class WheelLoop:
    """Wheel firmware in the same run (firmware in the loop, slice FIL-19,
    owner answer Q4): ``plants`` as ``SimulationService(wheel_plants=...)``,
    on a run copy whose step is the device period. The program still steps
    at the flight software's period, every ``hold_steps`` device steps, and
    its configuration digest is checked against ``scenario``, the scenario
    before the copy."""

    plants: dict
    hold_steps: int
    scenario: object


class SilCancelled(Exception):
    """The user stopped the run; what was simulated and compared so far."""

    def __init__(self, partial_result, report: SilReport):
        super().__init__("SIL run cancelled")
        self.partial_result = partial_result
        self.report = report


class SilRunError(SilError):
    """The run failed; ``report`` holds what was measured and the program's
    output, ``failure`` where and how it failed."""

    def __init__(self, message: str, report: SilReport | None, failure: SilFailure | None = None):
        super().__init__(message)
        self.report = report
        self.failure = failure


# Signals a crashed program most often dies of, in words an engineer looks up less often than the number.
_SIGNAL_WORDS = {"SIGSEGV": "segmentation fault", "SIGHUP": "hang-up", "SIGQUIT": "quit", "SIGALRM": "alarm", "SIGABRT": "abort (a failed assert or abort())",
                 "SIGFPE": "arithmetic exception", "SIGILL": "illegal instruction", "SIGBUS": "bus error",
                 "SIGKILL": "killed", "SIGTERM": "terminated", "SIGTRAP": "trace or breakpoint trap",
                 "SIGINT": "interrupted", "SIGPIPE": "broken pipe", "SIGSYS": "bad system call",
                 "SIGXCPU": "processor time limit exceeded", "SIGXFSZ": "file size limit exceeded"}
# Signal numbers that Linux and macOS share (POSIX); others are read from this system's signal module.
_POSIX_SIGNALS = {1: "SIGHUP", 2: "SIGINT", 3: "SIGQUIT", 4: "SIGILL", 5: "SIGTRAP", 6: "SIGABRT", 8: "SIGFPE",
                  9: "SIGKILL", 11: "SIGSEGV", 13: "SIGPIPE", 14: "SIGALRM", 15: "SIGTERM"}


def _signal_name(number: int, platform: str) -> str | None:
    if number in _POSIX_SIGNALS:
        return _POSIX_SIGNALS[number]
    if platform != sys.platform:
        return None
    try:
        return signal.Signals(number).name
    except ValueError:
        return None


# Windows exception codes a crashed program exits with (NTSTATUS).
_WINDOWS_STATUS = {0xC0000005: "access violation", 0xC00000FD: "stack overflow",
                   0xC0000094: "integer division by zero", 0xC000001D: "illegal instruction",
                   0xC0000409: "stack buffer overrun (a failed security check or abort())",
                   0xC0000374: "heap corruption", 0xC000008E: "floating-point division by zero",
                   0xC0000096: "privileged instruction", 0x80000003: "breakpoint",
                   0xC0000135: "a DLL was not found", 0xC0000139: "an entry point was not found in a DLL",
                   0xC000013A: "stopped by Ctrl+C", 0xC0000017: "out of memory",
                   # ERROR_NOT_ENOUGH_QUOTA or STATUS_QUOTA_EXCEEDED: the exit status of a process past its
                   # Job Object's time limit (FIL-07); Windows gives either one
                   0x00000718: "processor time limit exceeded (the Job Object's limit)",
                   0xC0000044: "processor time limit exceeded (the Job Object's limit)"}


def describe_exit_status(code: int | None, platform: str = sys.platform) -> str:
    """An exit status in words: "status 3", "segmentation fault (SIGSEGV,
    signal 11)" for -11 on POSIX, "access violation (0xC0000005)" on
    Windows; "" for None (FSW-UX-08: a crash said "status -11" only)."""
    if code is None:
        return ""
    if platform == "win32":
        unsigned = code & 0xFFFFFFFF
        if unsigned in _WINDOWS_STATUS:
            return f"{_WINDOWS_STATUS[unsigned]} (0x{unsigned:08X})"
        return f"status {code}" if unsigned < 0x80000000 else f"status 0x{unsigned:08X}"
    if code < 0:
        name = _signal_name(-code, platform)
        if name is None:
            return f"signal {-code}"
        return f"{_SIGNAL_WORDS.get(name, name)} ({name}, signal {-code})"
    if 128 < code < 128 + 65:  # a shell (or a wrapper) reports its child's signal N as status 128 + N
        name = _signal_name(code - 128, platform)
        if name is None:
            return f"status {code}"
        return f"status {code} (how a shell reports {_SIGNAL_WORDS.get(name, name)}, {name}, in a program it ran)"
    return f"status {code}"


def attach_hint(pid: int, wrapper: list[str] | None = None, platform: str = sys.platform,
                ptrace_scope: str | None = None) -> str:
    """What debug mode tells the engineer once the program runs: its
    process id and how to attach a debugger to it (FSW-UX-16)."""
    if wrapper:
        return (f"debug mode: the flight software runs through {shlex.join(wrapper)} as process {pid}; no time "
                "limits")
    return f"debug mode: the flight software is process {pid}; attach with: {attach_command(pid, platform, ptrace_scope)}. " \
        "No time limits."


def attach_command(pid: int, platform: str = sys.platform, ptrace_scope: str | None = None) -> str:
    """The command (or the place) that attaches a debugger to process
    ``pid`` on ``platform`` (FSW-UX-16)."""
    if platform == "win32":
        attach = f"Visual Studio (Debug > Attach to Process), or windbg -p {pid}"
    elif platform == "darwin":
        attach = f"lldb -p {pid}"
    else:
        if ptrace_scope is None:
            try:
                ptrace_scope = Path("/proc/sys/kernel/yama/ptrace_scope").read_text().strip()
            except OSError:
                ptrace_scope = "0"
        attach = f"gdb -p {pid}" if ptrace_scope in ("", "0") else \
            f"sudo gdb -p {pid} (this system lets only root attach: kernel.yama.ptrace_scope is {ptrace_scope})"
    return attach



def check_binary(path) -> Path:
    """The program as an absolute path, or :class:`SilError` saying why it
    cannot be run."""
    binary = Path(path).expanduser()
    if not binary.is_file():
        raise SilError(f"{binary} is not a file")
    if sys.platform != "win32" and not is_python(binary) and not os.access(binary, os.X_OK):
        raise SilError(f"{binary} is not executable")
    return binary.resolve()


def check_runnable(scenario, spacecraft_name: str) -> None:
    """:class:`SilError` when this scenario's spacecraft cannot be run in
    the loop."""
    from ..engine import long_run
    from ..fsw_export.capture import CaptureError, check_exportable

    try:
        check_exportable(scenario, spacecraft_name)
    except CaptureError as exc:
        raise SilError(str(exc)) from None
    if long_run.needs_segments(scenario):
        raise SilError("SIL runs one simulation; this run is longer than one segment. Shorten the duration.")


def _bytes_at(address: int, size: int) -> bytes:
    return ctypes.string_at(address, size)


def _port_specs(graph, ports) -> list[PortSpec]:
    return [PortSpec(p.name, p.message_type, graph.message_types[p.message_type].size,
                     graph.message_types[p.message_type].hash) for p in ports]


def _bridge_step(bridge, time_ns: int) -> None:
    """One device step of the bridge: a program step, or between program
    steps (:class:`WheelLoop`) the program's last outputs again."""
    bridge.device_steps += 1
    if (bridge.device_steps - 1) % bridge.hold_steps:
        _write_held(bridge, time_ns)
    else:
        bridge._step(time_ns)


def _write_held(bridge, time_ns: int) -> None:
    """The program's last outputs into the modules' output messages, which the actuators read."""
    for (container, payload, address, size, module_id), data in zip(bridge.writers, bridge.held):
        ctypes.memmove(address, data, size)
        container.write(payload, time_ns, module_id)


def _exchange(bridge, time_ns: int) -> None:
    """One program step of the bridge: the RESET first, then the step's
    inputs out (with the boundary faults, slice SW-14), its answer
    compared with the reference, and the commands into the plant."""
    if not bridge.reset_sent:
        bridge.last_sent = ("reset", 0, bridge.reset_tap.time_ns, list(bridge.reset_tap.payloads))
        bridge.session.reset(bridge.reset_tap.time_ns, bridge.reset_tap.payloads)
        bridge.recorder.reset(bridge.reset_tap.time_ns, bridge.reset_tap.payloads)
        bridge.reset_sent = True
    inputs = [_bytes_at(a, s) for a, s in bridge.inputs]
    if bridge.faults:
        if bridge.faults.skip(time_ns):
            _write_held(bridge, time_ns)
            return
        inputs = bridge.faults.inputs(time_ns, inputs)
    if bridge.pacer is not None:
        bridge.pacer.wait(time_ns)
    bridge.commands.send(bridge.session, time_ns)
    bridge.steps_sent += 1
    bridge.last_sent = ("step", bridge.steps_sent, time_ns, inputs)
    reply = bridge.session.step(time_ns, inputs)
    reference = [_bytes_at(a, s) for a, s in bridge.reference]
    bridge.recorder.step(time_ns, inputs, reply, reference)
    if reply is None:
        bridge.report.dropped_steps += 1
        if len(bridge.report.first_dropped_times_s) < 20:
            bridge.report.first_dropped_times_s.append(time_ns * 1e-9)
    else:
        bridge.comparator.add(time_ns * 1e-9, reply.outputs + reply.telemetry, reference)
        _stop_if_over(bridge.stop_above, bridge.comparator.step_worst)
        bridge.round_trips.append(reply.round_trip_ns)
        bridge.executions.append(reply.execution_ns)
        outputs = bridge.faults.outputs(time_ns, reply.outputs) if bridge.faults else reply.outputs
        for i, payload in enumerate(outputs):
            if payload is not None:
                bridge.held[i] = payload
    _write_held(bridge, time_ns)


def _make_classes():
    """The Basilisk-side classes, defined only once Basilisk is imported."""
    from Basilisk.architecture import messaging, sysModel
    from Basilisk.utilities import SimulationBaseClass

    class Bridge(sysModel.SysModel):
        def __init__(self):
            super().__init__()
            self.ModelTag = "silBridge"
            self.pending = True  # not yet in the task
            self.failure: BaseException | None = None
            self.session: SimulationSide | None = None
            self.stop_above: float | None = None
            self.recorder = NoRecorder()
            self.faults = None
            self.commands = CommandPlan()

        def configure(self, graph, session, comparator, reset_tap, report, stop_above=None, recorder=None,
                      hold_steps: int = 1, faults=None, pacer=None, commands=None):
            self.session, self.comparator, self.reset_tap, self.report = session, comparator, reset_tap, report
            self.faults = faults  # sil.faults.FaultSchedule, or None (slice SW-14)
            self.commands = commands or CommandPlan()  # sil.commands (slice SW-19)
            self.pacer = pacer  # sil.pacing.Pacer, or None: as fast as the program answers (I42-23)
            self.hold_steps = int(hold_steps)  # device steps per program step (WheelLoop); 1: every step
            self.device_steps = 0
            self.stop_above = stop_above
            self.recorder = recorder or NoRecorder()
            self.inputs = [graph.input_source[p.name] for p in graph.inputs]
            keys = [p.producer for p in graph.outputs + graph.telemetry]
            self.reference = [graph.output_sizes[k] for k in keys]
            self.writers = []
            for port in graph.outputs:
                container = graph.output_container[port.producer]
                producer = next(m for m in graph.fsw_models if graph.names[id(m)] == port.producer.split(".")[0])
                payload = getattr(messaging, f"{port.message_type}MsgPayload")()
                self.writers.append((container, payload, int(payload.this), graph.message_types[port.message_type].size,
                                     int(producer.moduleID)))
            self.held = [bytes(size) for _, _, _, size, _ in self.writers]
            self.reset_sent = False
            # What was sent last, for the failure report: ("reset" or "step", step number, time [ns], inputs)
            self.last_sent: tuple[str, int, int, list] | None = None
            self.steps_sent = 0
            self.round_trips: list[int] = []
            self.executions: list[int] = []

        def UpdateState(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.session is None or self.failure is not None:
                return
            try:
                _bridge_step(self, int(CurrentSimNanos))
            except BaseException as exc:
                self.failure = exc
                raise

        def _step(self, time_ns: int) -> None:
            _exchange(self, time_ns)

    class ResetTap(sysModel.SysModel):
        """Last in the task: the inputs once every model has reset."""

        def __init__(self, graph):
            super().__init__()
            self.ModelTag = "silBridgeResetTap"
            self.graph = graph
            self.payloads: list[bytes | None] = []
            self.time_ns = 0
            self.done = False

        def Reset(self, CurrentSimNanos):  # noqa: N802,N803 -- Basilisk's names
            if self.done:
                return
            self.done = True
            self.time_ns = int(CurrentSimNanos)
            for port in self.graph.inputs:
                container, address, size = self.graph.input_container[port.name]
                written = bool(container.headerPointer.isWritten)
                self.payloads.append(_bytes_at(address, size) if written else None)

    def simulation_class(after_tag: str, bridge):
        class BridgeSimulation(SimulationBaseClass.SimBaseClass):
            """SimBaseClass that adds ``bridge`` right after the model
            tagged ``after_tag``, at that model's priority."""

            def AddModelToTask(self, TaskName, NewModel, ModelData=None, ModelPriority=-1):  # noqa: N802,N803
                super().AddModelToTask(TaskName, NewModel, ModelData, ModelPriority)
                if bridge.pending and str(getattr(NewModel, "ModelTag", "")) == after_tag:
                    bridge.pending = False
                    priority = ModelData if isinstance(ModelData, int) else ModelPriority
                    super().AddModelToTask(TaskName, bridge, priority)

        return BridgeSimulation

    return Bridge, ResetTap, simulation_class


class _Program:
    """The external flight software as a child process. Its whole output
    goes to ``log_path`` (a temporary file unless one is given), except
    with a wrapper, which gets this process's terminal."""

    def __init__(self, binary: Path, address: str, token: str, wrapper: list[str] | None = None,
                 log_path: str | None = None, popen_options: dict | None = None):
        self.wrapper = list(wrapper or [])
        self.stopped_by_us = False  # killed at the end: its exit status is ours, not the program's
        self._temporary = None
        self._log = None
        self.log_path: Path | None = None
        if not self.wrapper:
            if log_path:
                self.log_path = Path(log_path)
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
            else:
                self._temporary = Path(tempfile.mkdtemp(prefix="sms-sil-log-"))
                self.log_path = self._temporary / "fsw.log"
            self._log = self.log_path.open("wb")
        env = dict(os.environ)
        env[SESSION_VARIABLE] = token
        output = {} if self.wrapper else {"stdin": subprocess.DEVNULL, "stdout": self._log, "stderr": subprocess.STDOUT}
        # No shell; the path the user confirmed with two fixed arguments, after the wrapper the user typed.
        self.process = subprocess.Popen(self.wrapper + [*program_command(binary), "sil", address],  # noqa: S603
                                        cwd=str(binary.parent), env=env, **output, **(popen_options or {}))

    @property
    def pid(self) -> int:
        return self.process.pid

    def exit_status(self, wait_s: float = 0.0) -> int | None:
        """The exit status, waiting at most ``wait_s`` for it; None while it runs."""
        code = self.process.poll()
        if code is None and wait_s > 0.0:
            try:
                code = self.process.wait(timeout=wait_s)
            except subprocess.TimeoutExpired:
                return None
        return code

    def exit_reason(self, wait_s: float = 0.0) -> str | None:
        """Why the program ended, with its last line of output; None while
        it runs. ``wait_s``: wait that long for it to end (a closed link is
        often seen just before the exit)."""
        code = self.exit_status(wait_s)
        if code is None:
            return None
        tail = self.log_tail().strip().splitlines()
        last = f" ({tail[-1]})" if tail else ""
        text = describe_exit_status(code)
        who = f"the wrapper {Path(self.wrapper[0]).name}" if self.wrapper else "the program"
        if text == f"status {code}":
            return f"{who} exited with status {code}{last}"
        return f"{who} ended with {text}{last}"

    def log_tail(self) -> str:
        if self._log is None:
            return ""
        try:
            self._log.flush()
            with self.log_path.open("rb") as handle:
                handle.seek(0, os.SEEK_END)
                handle.seek(max(0, handle.tell() - 4 * _LOG_TAIL))
                data = handle.read()
        except (OSError, ValueError):
            return ""
        return without_debug(data.decode("utf-8", "replace"))[-_LOG_TAIL:]  # debug lines are plotted (SW-12)

    def stop(self, wait_s: float | None, should_cancel: Callable[[], bool] | None = None) -> None:
        """Waits ``wait_s`` (None: until it exits or ``should_cancel``) for
        the program to exit, then kills it."""
        end = None if wait_s is None else time.perf_counter() + wait_s
        while self.process.poll() is None:
            remaining = 0.2 if end is None else min(0.2, end - time.perf_counter())
            if remaining <= 0.0 or (should_cancel is not None and should_cancel()):
                self.stopped_by_us = True
                self.process.kill()
                self.process.wait(timeout=5.0)
                return
            try:
                self.process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                pass

    def close(self, keep_log: bool) -> str:
        """Closes the output file; deletes a temporary one unless
        ``keep_log``. The path of the output kept, else ""."""
        if self._log is not None:
            self._log.close()
        if self._temporary is not None and not keep_log:
            shutil.rmtree(self._temporary, ignore_errors=True)
            return ""
        return str(self.log_path) if self.log_path is not None else ""


def run_sil(scenario, spacecraft_name: str, options: SilOptions, model_base_dir: str | None = None,
            on_progress: Callable | None = None, should_cancel: Callable[[], bool] | None = None,
            on_started: Callable[[int, str], None] | None = None, on_live: Callable[[LiveState], None] | None = None,
            wheel_loop: WheelLoop | None = None):
    """Runs ``scenario`` with ``spacecraft_name``'s flight software in
    ``options.binary`` (``model_base_dir`` as for ``SimulationService``). Returns ``(ResultSet, SilReport)``; raises
    :class:`SilRunError` (with the report so far and a :class:`SilFailure`) when the run fails, and
    :class:`SilCancelled` when ``should_cancel`` stops it. ``on_started(pid, text)`` is called once the
    program has started, in debug mode with the text of :func:`attach_hint`. ``on_live(LiveState)`` is called
    with each progress chunk (review FSW-UX-15, slice SW-15). ``wheel_loop`` flies wheel firmware in the
    same run: ``scenario`` is then its run copy (see :class:`WheelLoop`)."""
    binary = check_binary(options.binary)
    options = with_trace_log(options)
    sha256 = file_sha256(binary)
    if options.expected_sha256 is not None and sha256 != options.expected_sha256:
        raise SilError(f"{binary} changed after you confirmed it (SHA-256 {sha256[:16]}..., confirmed "
                       f"{options.expected_sha256[:16]}...); start the run again")
    if options.wrapper and shutil.which(options.wrapper[0]) is None:
        raise SilError(f"the wrapper {options.wrapper[0]} was not found")
    timeouts = Timeouts.debug() if options.debugging else options.timeouts
    cancel = should_cancel or (lambda: False)

    from ..engine.service import SimulationCancelled
    from ..fsw_export.digest import fsw_config_digest

    check_runnable(scenario, spacecraft_name)
    run, notes = _sil_copy(scenario, options)

    Bridge, ResetTap, simulation_class = _make_classes()
    service, bridge, graph = _build(run, spacecraft_name, model_base_dir, Bridge, simulation_class,
                                    wheel_loop.plants if wheel_loop is not None else None)
    hold = wheel_loop.hold_steps if wheel_loop is not None else 1
    rate_ns = graph.rate_ns * hold  # [ns] the program's period

    expected = Expected(_port_specs(graph, graph.inputs), _port_specs(graph, graph.outputs),
                        _port_specs(graph, graph.telemetry), rate_ns)
    flown = wheel_loop.scenario if wheel_loop is not None else scenario
    scenario_digest = fsw_config_digest(flown, spacecraft_name)
    report = SilReport(spacecraft=spacecraft_name, binary=str(binary), binary_sha256=sha256, fsw_name="",
                       fsw_config_digest="", scenario_config_digest=scenario_digest,
                       contract_version=CONTRACT_VERSION, rate_ns=rate_ns, address_kind="", warnings=notes,
                       provenance=output_provenance.scenario_record(flown))
    layouts = {name: mtype.layout for name, mtype in graph.message_types.items()}
    faults = _faults(flown, spacecraft_name, expected, layouts, report)
    duration_s = run.sim_settings.duration_days * 86400.0  # [s]
    expected_steps = int(duration_s * 1e9 // rate_ns) + 1
    comparator = Comparator(expected.outputs, expected.telemetry, layouts, expected_steps)
    reset_tap = ResetTap(graph)
    service.scSim.AddModelToTask(getattr(service, "fsw_task_name", service.dyn_task_name), reset_tap, -10**6)

    try:
        listener = PipeLink() if options.transport == "pipe" else Listener(options.transport)
    except OSError as exc:  # no socket could be opened: a SilError like the rest, not a raw OSError (L23)
        raise SilError(f"could not open the link for the flight software ({options.transport}): {exc}") from exc
    report.address_kind = listener.kind
    token = secrets.token_hex(16)
    # Again, right before the start: building the simulation above takes seconds, and a program swapped in
    # meanwhile must not run (security analysis S-15).
    if file_sha256(binary) != sha256:
        listener.close()
        raise SilError(f"{binary} changed after you confirmed it (while the simulation was being built); start the "
                       "run again")
    program = _start(binary, listener, token, options, on_started)
    record = GuidanceTap(recorder(options, expected, report), expected.inputs,
                         list(expected.outputs) + list(expected.telemetry), layouts)

    def gone() -> str | None:
        reason = program.exit_reason()
        return reason or ("stopped before the flight software connected" if cancel() else None)

    session = None
    result = None
    failed = False
    try:
        try:
            transport = listener.accept(timeouts.handshake_s, gone)
        except SilError as exc:
            raise SilError(f"{binary.name} did not connect: {exc}") from None
        session = SimulationSide(transport, token, expected, timeouts, lambda: program.exit_reason(wait_s=2.0),
                                 should_stop=cancel)
        hello = session.handshake()
        report.fsw_name = hello.name
        report.contract_version = hello.version
        report.fsw_config_digest = hello.config_digest
        if hello.config_digest == UNKNOWN_DIGEST:
            report.warnings.append("not exported from SpaceMissionStudio (no configuration digest)")
        elif hello.config_digest != scenario_digest:
            report.warnings.append("stale export: built from another configuration than this scenario's")
        commands = _commands(flown, spacecraft_name)
        note = commands.check(hello)
        if note:
            report.warnings.append(note)
        bridge.configure(graph, session, comparator, reset_tap, report, options.stop_above, record, hold,
                         faults, Pacer(options.pace) if options.pace else None, commands)
        service.initialize()
        progress = _with_live(on_progress, on_live, spacecraft_name, comparator, report, expected_steps,
                              options.stop_above)
        try:
            result = service.run_live(progress, should_cancel=should_cancel)
        except SimulationCancelled as exc:
            _finish(report, bridge, comparator)
            report.warnings.append("cancelled before the end")
            session.bye()
            program.stop(timeouts.bye_s)
            raise SilCancelled(exc.partial_result, report) from None
        except Exception as exc:  # noqa: BLE001 -- the bridge's own failure is the one to report
            if bridge.failure is not None:
                raise SilError(str(bridge.failure)) from None
            raise SilError(f"the simulation failed: {exc}") from None
        _finish(report, bridge, comparator)
        record.keep(report)
        report.completed = True
        if result.provenance is not None:  # the run flown: the SIL copy, without its sequence or Monte Carlo
            report.provenance["run"] = result.provenance_record()
        session.bye()
        # Our end closes first: the program then sees the link end and exits
        # at once (fsw_transport_socket.c reads to the end before it closes,
        # so its last frame is never lost; audit M15).
        session.transport.close()
        # A wrapper (a debugger) may stay open after the program has ended: wait until the engineer quits it.
        program.stop(None if options.wrapper else timeouts.bye_s, cancel)
        report.debug = read_log(program.log_path)
        return result, report
    except SilError as exc:
        failed = True
        if session is not None:
            session.send_error(f"the simulation stopped the run: {exc}")
            session.transport.close()
        _finish(report, bridge, comparator)
        program.stop(None if options.wrapper else 0.5, cancel)
        report.log_tail = program.log_tail()
        report.debug = read_log(program.log_path)
        failure = _failure(bridge, program, graph, layouts)
        message = _failure_message(str(exc), failure, program)
        failure.log_path = program.close(keep_log=True)
        failure.message = message
        report.failure = failure  # in memory only: the report's JSON has it as its first warning
        raise SilRunError(message, report, failure) from None
    finally:
        program.stop(0.5)
        if not report.log_tail:
            report.log_tail = program.log_tail()
        if session is not None:
            session.transport.close()
        listener.close()
        if not failed:
            program.close(keep_log=False)
        record.close(report)


def _stop_if_over(limit: float | None, step_worst: tuple[float, str]) -> None:
    """Raises :class:`SilError` when the step's largest |residual| is over
    the "stop above" ``limit`` (review FSW-UX-15, slice SW-15)."""
    value, name = step_worst
    if limit is not None and value > limit:
        raise SilError(f"stopped at the first residual over {limit:g}: {name} differs by {value:.6g}")


def _with_live(on_progress, on_live, spacecraft: str, comparator: Comparator, report: SilReport,
               expected_steps: int, stop_above: float | None):
    """``on_progress`` for ``run_live``, telling ``on_live`` the state first."""
    def progress(partial, fraction):
        if on_live is not None:
            worst, name, at, unit = comparator.worst
            on_live(LiveState(spacecraft, comparator.steps, expected_steps, comparator.last_time_s, worst, name,
                              at, unit, report.dropped_steps, stop_above, comparator.live_result(spacecraft)))
        if on_progress is not None:
            on_progress(partial, fraction)

    return progress


def _start(binary: Path, listener, token: str, options: SilOptions,
           on_started: Callable[[int, str], None] | None) -> _Program:
    """The program started (through the wrapper, if any); ``on_started``
    told its process id, with the attach command in debug mode."""
    try:
        program = _Program(binary, listener.address, token, options.wrapper, options.log_path,
                           listener.popen_options())
    except OSError as exc:
        listener.close()
        raise SilError(f"could not start {binary.name}: {exc}") from None
    listener.started()
    if on_started is not None:
        on_started(program.pid, attach_hint(program.pid, options.wrapper) if options.debugging else "")
    return program


def _sil_copy(scenario, options: SilOptions):
    """The scenario as SIL runs it (no sequence, no Monte Carlo) and the
    notes that say what differs."""
    from ..schema.command import runs_sequence

    run = copy.deepcopy(scenario)
    notes = []
    if runs_sequence(run.mission_sequence):
        notes.append("mission sequence not run in SIL: the set duration only")
    run.mission_sequence = []
    if run.monte_carlo.enabled:
        notes.append("Monte Carlo off in SIL: one nominal run")
        run.monte_carlo.enabled = False
    if options.debugging:
        notes.append("debug mode: no handshake or step time limit and no deadline; the timing is not "
                     "representative")
    return run, notes


def _build(run, spacecraft_name: str, model_base_dir, bridge_class, simulation_class, wheel_plants=None):
    """The simulation with the bridge after the last flight-software
    module: ``(service, bridge, graph)``. ``wheel_plants`` as the service's."""
    from ..engine.service import SimulationService
    from ..fsw_export.capture import CaptureError, read_graph

    try:
        dry = SimulationService(copy.deepcopy(run))
        dry.build(initialize=False)
        last_tag = read_graph(dry, spacecraft_name).last_tag
        del dry
        bridge = bridge_class()
        service = SimulationService(run, simulation_class=simulation_class(last_tag, bridge),
                                    model_base_dir=model_base_dir, wheel_plants=wheel_plants)
        service.build(initialize=False)
        if bridge.pending:
            raise SilError(f"the SIL bridge could not be placed after {last_tag}")
        return service, bridge, read_graph(service, spacecraft_name)
    except CaptureError as exc:
        raise SilError(str(exc)) from None


def _failure_message(message: str, failure: SilFailure, program: _Program) -> str:
    """``message`` with how the program ended and where, when it does not
    say so yet: "... ended with segmentation fault (SIGSEGV, signal 11)
    (at t = 100.1 s, step 1001)"."""
    if failure.exit_text and not program.stopped_by_us and failure.exit_text not in message \
            and f"status {failure.exit_status}" not in message:
        message += f"; {'the wrapper' if program.wrapper else 'the program'} ended with {failure.exit_text}"
    where = failure.where()
    if where and "t = " not in message:
        message += f" ({where})"
    return message


def _failure(bridge, program: _Program, graph, layouts: dict) -> SilFailure:
    """Where the run failed, from what the bridge sent last."""
    status = program.exit_status()
    failure = SilFailure(phase="start", exit_status=status,
                         exit_text="" if program.stopped_by_us else describe_exit_status(status))
    last = getattr(bridge, "last_sent", None)
    if last is None:  # before the RESET: at the start, the connection or the handshake
        return failure
    phase, step, time_ns, inputs = last
    failure.phase, failure.time_s = phase, time_ns / 1e9  # [s]
    failure.step = step if phase == "step" else None
    try:
        from ..fsw_export.documents import payload_units

        units = {p.message_type: payload_units(p.message_type) for p in graph.inputs}
        failure.last_inputs = payload_values(_port_specs(graph, graph.inputs), layouts, inputs, units)
    except Exception:  # noqa: BLE001 -- the failure report must not fail itself; the inputs are extra
        failure.last_inputs = []
    return failure


def _faults(scenario, spacecraft: str, expected: Expected, layouts: dict, report: SilReport):
    """The scenario's boundary faults for the run (slice SW-14); a run with
    faults says so in its first warning."""
    faults = schedule_for(scenario, spacecraft, expected.inputs, expected.outputs, layouts)
    if faults:
        report.warnings.append(f"run with {len(faults.active)} fault(s) at the boundary from the scenario: the "
                               "residuals show what they changed")
    return faults


def _commands(scenario, spacecraft: str) -> CommandPlan:
    """The scenario's commands to ``spacecraft``'s program (slice SW-19)."""
    section = getattr(scenario, "firmware", None)
    setup = section.sil_setup(spacecraft) if section is not None else None
    return CommandPlan(setup.commands if setup is not None else ())


def _finish(report: SilReport, bridge, comparator: Comparator) -> None:
    comparator.finish(report)
    faults = getattr(bridge, "faults", None)
    if faults:
        report.faults = faults.rows()
    pacer = getattr(bridge, "pacer", None)
    if pacer is not None:
        report.pacing = pacer.summary()
    report.commands = bridge.commands.rows
    bridge.commands.write(bridge.recorder.folder)
    if bridge.session is not None:
        report.events, report.events_left_out = event_rows(bridge.session.events), bridge.session.events_left_out
    report.steps = comparator.steps + report.dropped_steps
    report.late_replies = bridge.session.late_replies if bridge.session is not None else 0
    report.round_trip = timing_summary(getattr(bridge, "round_trips", []))
    report.execution = timing_summary(getattr(bridge, "executions", []))
    report.histograms = {"round_trip": timing_histogram(getattr(bridge, "round_trips", [])),
                         "execution": timing_histogram(getattr(bridge, "executions", []))}
