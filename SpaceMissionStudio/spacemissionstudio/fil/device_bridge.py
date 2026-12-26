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
"""One session with one device firmware (design sections 6 and 8.6).

:class:`DeviceLink` starts the firmware program under the process guard
(``fil.guard``) with the pipe link, checks its ``HELLO`` against the
interface's ports and rate, and then sends ``RESET`` and one ``STEP`` per
device step. Payloads are the interface's signal dictionaries
(:meth:`..fil.interfaces.Interface.pack`). Every failure of the program
(a crash, a hang, a wrong port, a broken frame) is a :class:`DeviceError`
whose text says what happened and why the program ended; the caller
keeps running.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from pathlib import Path

from ..sil.contract import SESSION_VARIABLE, ContractError, SilError
from ..sil.session import Expected, SimulationSide, Timeouts
from ..sil.transport import PipeLink, SilLinkClosed
from .guard import Guarded, GuardError, Limits, new_run_dir


class DeviceError(RuntimeError):
    """The firmware failed; the text says how, and why it ended."""


@dataclass
class DeviceStep:
    """One step's answer. ``outputs`` is None when the step was dropped
    (late) or an output was not written (``unwritten``)."""

    outputs: dict | None
    telemetry: dict | None
    execution_ns: int  # [ns] the program's own step time
    round_trip_ns: int  # [ns] STEP sent to OUTPUT received
    dropped: bool = False
    unwritten: bool = False


class DeviceLink:
    """A firmware program for one device of ``interface``, run as
    ``<program> sil pipe:<read>,<write>``."""

    def __init__(self, program: str | Path, interface, device: str, rate_ns: int, limits: Limits | None = None,
                 run_dir: Path | None = None, timeouts: Timeouts | None = None):
        self.program = Path(program)
        self.interface = interface
        self.device = device
        self.rate_ns = int(rate_ns)
        self.limits = limits if limits is not None else Limits()
        self.run_dir = Path(run_dir) if run_dir is not None else new_run_dir()
        self.timeouts = timeouts if timeouts is not None else Timeouts(handshake_s=20.0, step_s=10.0)  # [s]
        self.guarded: Guarded | None = None
        self.side: SimulationSide | None = None
        self._link: PipeLink | None = None
        specs = interface.port_specs()
        self._expected = Expected(specs["inputs"], specs["outputs"], specs["telemetry"], self.rate_ns)
        self._input_groups = interface.port_groups()["inputs"]
        self._has_telemetry = bool(specs["telemetry"])

    # ---------------------------------------------------------------- life
    def start(self) -> None:
        """Starts the program and checks its ``HELLO``."""
        if not self.program.is_file():
            raise DeviceError(f"could not start {self.program.name}: there is no such program ({self.program}); "
                              "build the firmware first")
        link = PipeLink()
        token = secrets.token_hex(16)
        try:
            self.guarded = Guarded([str(self.program), "sil", link.address], self.run_dir, self.limits,
                                   extra_env={SESSION_VARIABLE: token}, popen_options=link.popen_options())
        except GuardError as exc:
            link.close()
            raise DeviceError(str(exc)) from None
        link.started()
        self._link = link
        transport = self._call(link.accept, self.timeouts.handshake_s, self._gone)
        self.side = SimulationSide(transport, token, self._expected, self.timeouts, describe_exit=self._exit_text)
        hello = self._call(self.side.handshake)
        if hello.name != self.device:
            self.close()
            raise DeviceError(f"the firmware names its device {hello.name!r}, the bench runs {self.device!r}: "
                              "build it for this device")

    def _gone(self) -> str | None:
        return self.guarded.exit_reason() if self.guarded is not None else None

    def _exit_text(self) -> str:
        if self.guarded is None:
            return ""
        if self.guarded.poll() is None:
            self.guarded.wait(2.0)  # [s] a crashing program is usually gone by now
        return self.guarded.exit_reason() or ""

    def _call(self, function, *args):
        try:
            return function(*args)
        except (SilError, ContractError, SilLinkClosed) as exc:
            reason = self._exit_text()
            text = str(exc)
            if reason and reason not in text:
                text = f"{text}; {reason}"
            self.close()
            raise DeviceError(text) from None

    def _inputs(self, config: dict | None, inputs: dict) -> list[bytes | None]:
        payloads = []
        for group in self._input_groups:
            if group == "config":
                payloads.append(self.interface.pack("config", config) if config is not None else None)
            else:
                payloads.append(self.interface.pack(group, inputs))
        return payloads

    def reset(self, time_ns: int, config: dict, inputs: dict) -> None:
        """``RESET`` with the configuration and the first inputs."""
        self._call(self.side.reset, int(time_ns), self._inputs(config, inputs))

    def step(self, time_ns: int, inputs: dict) -> DeviceStep:
        """One ``STEP``: the configuration port is not sent again."""
        reply = self._call(self.side.step, int(time_ns), self._inputs(None, inputs))
        if reply is None:
            return DeviceStep(None, None, 0, 0, dropped=True)
        telemetry = None
        if self._has_telemetry and reply.telemetry and reply.telemetry[0] is not None:
            telemetry = self.interface.unpack("telemetry", reply.telemetry[0])
        output = reply.outputs[0] if reply.outputs else None
        if output is None:
            return DeviceStep(None, telemetry, reply.execution_ns, reply.round_trip_ns, unwritten=True)
        return DeviceStep(self.interface.unpack("outputs", output), telemetry, reply.execution_ns,
                          reply.round_trip_ns)

    def output_tail(self) -> str:
        """The program's last output (``fil.guard.LOG_TAIL`` characters)."""
        return self.guarded.log_tail() if self.guarded is not None else ""

    def close(self) -> str:
        """``BYE`` if the session still runs, then stops the program; the
        reason it ended."""
        if self.side is not None and self.guarded is not None and self.guarded.poll() is None:
            if self.side.bye():
                self.guarded.wait(self.timeouts.bye_s)
        self.side = None
        if self._link is not None:
            self._link.close()
            self._link = None
        reason = ""
        if self.guarded is not None:
            self.guarded.close()
            reason = self.guarded.exit_reason() or ""
        return reason

    def __enter__(self) -> DeviceLink:
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.close()
