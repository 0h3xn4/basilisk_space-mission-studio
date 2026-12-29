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

"""A run in a process of its own, for one that goes at real time with a
program outside the app (docs/cfs/CFS_PLAN.md, decision CFS-14).

The window and a run in one process share Python's lock. When the window
computes, a step waits up to 1.5 s for it. So :func:`fly` starts a child
process with a ``RunWorker`` of its own: its signals come through a pipe,
and the window's worker sends them on. Cancel goes the other way. The
results are the same as those of a run in the window.
"""

from __future__ import annotations

import logging
import multiprocessing
import threading

_POLL_S = 0.05  # [s] between two looks for Cancel
_LOOK_S = 0.25  # [s] between two reports of the link to cFS
_END_WAIT_S = 5.0  # [s] for a process to go before it is killed
_CANCEL_WAIT_S = 30.0  # [s] for a cancelled run to end by itself
#: The signals of a RunWorker that the child sends, each with its values.
_SIGNALS = ("finished_ok", "failed", "progress", "cancelled", "sil_report", "sil_live", "refused", "phase", "fraction",
            "cfs_started", "cfs_seen")
_LAST = ("finished_ok", "failed", "cancelled", "refused")  # one of these ends the run

_logger = logging.getLogger(__name__)


def fly(worker) -> None:
    """Fly the run of ``worker`` in a child process. Every signal of the
    child comes out of ``worker``; so does ``failed`` when the child ends
    without one of the last ones."""
    context = multiprocessing.get_context("spawn")  # a fresh interpreter: no Qt state forked into it
    here, there = context.Pipe()
    process = context.Process(target=_child, args=(type(worker), worker.scenario.to_dict(), worker.own_process_arguments(), there),
                              name="spacemissionstudio-run", daemon=True)
    process.start()
    there.close()  # so that the end of the child ends the pipe
    ended = False
    try:
        ended = _follow(worker, here)
        if not ended:
            process.join(_END_WAIT_S)
            worker.failed.emit(f"The process of the run ended without a result (exit code {process.exitcode}).")
    finally:
        if ended:
            process.join(_END_WAIT_S)  # let it end by itself
        for end in (process.terminate, process.kill):
            if process.is_alive():
                end()
                process.join(_END_WAIT_S)
        here.close()


def _follow(worker, pipe) -> bool:
    """Send the signals of the child on until its last one. False when it ended without one."""
    cancelling_s = 0.0  # [s] since Cancel, in polls
    shown = None
    while True:
        if worker.is_cancelled():
            if cancelling_s == 0.0:
                _send(pipe, ("cancel", None))
            cancelling_s += _POLL_S
            if cancelling_s > _CANCEL_WAIT_S:
                worker.failed.emit("The run did not stop, so its process was ended. It has no results.")
                return True
        if worker.cfs_message != shown:
            shown = worker.cfs_message
            _send(pipe, ("show", shown))
        try:
            if not pipe.poll(_POLL_S):
                continue
            name, values = pipe.recv()
        except (EOFError, OSError):
            return False
        getattr(worker, name).emit(*values)
        if name in _LAST:
            return True


def _send(pipe, request: tuple) -> None:
    try:
        pipe.send(request)
    except OSError:  # it has just ended: its last signal is still in the pipe
        _logger.info("The process of the run has ended before %s", request[0])


# -- the child process ----------------------------------------------------------------------------

def _child(worker_class, scenario_dict: dict, arguments: dict, pipe) -> None:
    from ..schema.scenario import Scenario

    sending = threading.Lock()  # the run and the look at the link both send

    def teller(name: str):
        def tell(*values) -> None:
            with sending:
                pipe.send((name, values))
        return tell

    worker = worker_class(Scenario.from_dict(scenario_dict), **arguments, in_own_process=True)
    for name in _SIGNALS:
        getattr(worker, name).connect(teller(name))
    look = _Look(worker, pipe, teller)
    look.start()
    worker.run()  # in this thread, the main one, as the command line does
    look.stop()


class _Look(threading.Thread):
    """Takes the requests of the window, and tells it what the link to cFS does."""

    def __init__(self, worker, pipe, teller) -> None:
        super().__init__(daemon=True)
        self._worker, self._pipe = worker, pipe
        self._tell_start, self._tell_seen = teller("cfs_started"), teller("cfs_seen")
        self._tell_phase = teller("phase")
        self._over = threading.Event()
        self._shown: int | None = None  # the message ID whose last octets the window shows
        self._told = False

    def stop(self) -> None:
        """No report comes after this."""
        self._over.set()
        self.join(_END_WAIT_S)

    def run(self) -> None:
        while not self._over.is_set():
            try:
                if self._pipe.poll(_LOOK_S):
                    self._take(*self._pipe.recv())
                    continue
            except (EOFError, OSError):  # the window has gone: nobody wants this run any more
                self._worker.request_cancel()
                return
            self._tell()

    def _take(self, request: str, value) -> None:
        if request == "cancel":
            self._worker.request_cancel()
        elif request == "show":
            self._shown = value

    def _tell(self) -> None:
        session = self._worker.cfs_session
        if session is None or not session.attached or self._over.is_set():
            return
        if not self._told:
            self._told = True
            self._tell_start(session.software)
            self._tell_phase("Propagating")  # at real time the first progress comes after a 60th of the run
        self._tell_seen(session.report(), session.last_message(self._shown) if self._shown is not None else "")
