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
"""One serial worker for the 3D model editor's slow steps (review ME-10).

A detailed CAD export (hundreds of thousands of triangles) takes seconds
to read, a second to derive the first time and a fraction of a second to
draw: the editor and its view hand those to a :class:`SerialWorker`, so
the window keeps answering (design rule 6). Small models are still
worked out on the GUI thread, at once, as before.

**A closed window does not wait for its job** (decision K44-15). The jobs
run in one pool of this module, which no window owns: a window closed
while a long job runs (a STEP file read) goes at once, and the job ends
later, unseen. Before, each worker had its own pool, a child of the
window, and Qt's deletion of that pool waited for the job on the GUI
thread: the window froze until the read ended. The module keeps each
job, and its result, until the GUI thread has seen it end, so what a job
refers to is let go on the GUI thread, never in the worker (SRelD K-44).
The application waits for the jobs still running when it quits, so no
thread runs while Python shuts down.
"""

from __future__ import annotations

import threading
import weakref
from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QObject, QThreadPool, Signal

# Above this many triangles a model is drawn, checked and measured in a worker: a 200 000-triangle model
# takes about 0.1 s to draw as a figure and 0.07 s to write as JSON, beyond design rule 6's 50 ms.
BACKGROUND_TRIANGLES = 50_000  # [-]
# Above this many parts a model is checked in a worker: each part is compared with its neighbours, which
# takes about 0.3 s for 240 parts.
BACKGROUND_PARTS = 40  # [-]

# The most jobs that run at the same time, one for each worker at most. Every open editor has five
# workers (read, derive, draw, check, measure), the thermal Generate dialog two; the pool makes a
# thread only when a job needs one, and lets it go after 30 s without work.
MAX_THREADS = 64


def triangle_count(derived) -> int:
    """The triangles of a derived model's parts."""
    return sum(len(part.mesh.triangles) for part in derived.parts if part.mesh is not None)


class _Job:
    """A job asked for, kept by the module until the GUI thread has seen
    it end: the worker that asked for it (weakly), what to run, and what
    came of it."""

    __slots__ = ("owner", "token", "call", "result", "error", "failure", "ended")

    def __init__(self, owner: SerialWorker, token: int, call: Callable) -> None:
        self.owner = weakref.ref(owner)
        self.token = token
        self.call = call
        self.result = None
        self.error = ""
        self.failure: BaseException | None = None  # kept, with its traceback, to be let go on the GUI thread
        self.ended = threading.Event()


# The jobs that run or whose end the GUI thread has not seen yet, by number.
_JOBS: dict[int, _Job] = {}
# The hub (on the GUI thread), its pool and the last job number.
_state: dict = {"hub": None, "pool": None, "count": 0}


class _Hub(QObject):
    """Brings a job's end to the GUI thread: the worker emits this
    object's signal, never its owner's, which may be deleted meanwhile
    (as ``monte_carlo_insight._Relay``). A child of the application, it
    lives as long as the application; it keeps no Python attribute (the
    toast follower's lesson, B11)."""

    done = Signal(int)  # the job's number

    def __init__(self, app: QCoreApplication | None) -> None:
        super().__init__(app)
        self.setObjectName("modelWorkerHub")
        self.done.connect(self._arrived)  # queued: emitted in the worker, this object on the GUI thread

    def _arrived(self, number: int) -> None:
        job = _JOBS.pop(number, None)
        if job is None:
            return
        owner = job.owner()
        if owner is not None and _alive(owner):
            owner._on_done(job.token, job.result, job.error)
        # The job, what it refers to and its result go here, on the GUI thread.


def _alive(obj: QObject) -> bool:
    from shiboken6 import isValid

    return isValid(obj)


def _hub() -> tuple[_Hub, QThreadPool]:
    """The hub and its pool, made on first use (on the GUI thread)."""
    hub = _state["hub"]
    if hub is None or not _alive(hub):
        app = QCoreApplication.instance()
        hub = _Hub(app)
        pool = QThreadPool(hub)
        pool.setMaxThreadCount(MAX_THREADS)
        if app is not None:
            app.aboutToQuit.connect(wait_for_all)
        _state["hub"], _state["pool"] = hub, pool
    return hub, _state["pool"]


def wait_for_all() -> None:
    """Until every job that runs is done (the application quits: no
    thread may run while Python shuts down)."""
    pool = _state["pool"]
    if pool is not None and _alive(pool):
        pool.waitForDone()


def jobs_running() -> int:
    """How many jobs run, or ended without the GUI thread seeing it yet."""
    return len(_JOBS)


def _run(hub: _Hub, number: int) -> None:
    job = _JOBS[number]
    call = job.call
    try:
        job.result = call()
    except Exception as exc:  # noqa: BLE001 -- said in the editor, never a crash of the window
        job.error, job.failure = f"{type(exc).__name__}: {exc}", exc
    ended = job.ended
    # The worker lets go of nothing that the job refers to: the module still holds the job, and the
    # GUI thread lets it go when it sees the end (K44-15).
    del job, call
    hub.done.emit(number)
    ended.set()


def _submit(owner: SerialWorker, token: int, call: Callable) -> threading.Event:
    """Start ``call`` in the pool for ``owner``; return the event set
    when it has run."""
    hub, pool = _hub()
    _state["count"] += 1
    number = _state["count"]
    job = _JOBS[number] = _Job(owner, token, call)
    pool.start(lambda: _run(hub, number))
    return job.ended


class SerialWorker(QObject):
    """Runs one job at a time in a worker thread. A job asked for
    while another runs waits, and a newer one replaces it: only the
    newest job's result is wanted. ``finished(result, error)`` arrives on
    the GUI thread for the newest job (``error`` "" when it worked, else
    its text and ``result`` None), unless :meth:`cancel` came after it.
    A worker deleted while its job runs does not wait for it (K44-15):
    the job ends later in the module's pool, and its result goes
    nowhere."""

    finished = Signal(object, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._running: threading.Event | None = None  # set when the running job has run
        self._pending: tuple[int, Callable] | None = None
        self._newest = 0  # the token of the newest job asked for; a cancel moves it on
        self._wanted: int | None = None  # the token whose result is wanted, None after it came or a cancel

    @property
    def busy(self) -> bool:
        """A job is running or waiting whose result is still wanted."""
        return self._wanted is not None

    def request(self, job: Callable) -> None:
        """Run ``job()`` (no arguments) in the worker, after the one
        running, if any; a job still waiting is dropped."""
        self._newest += 1
        self._wanted = self._newest
        if self._running is not None:
            self._pending = (self._newest, job)
        else:
            self._start(self._newest, job)

    def cancel(self) -> None:
        """No result is wanted from the jobs asked for so far (the one
        running finishes, unseen; the waiting one is dropped)."""
        self._newest += 1
        self._wanted = None
        self._pending = None

    def wait(self) -> None:
        """Until the running job is done (tests). Its result still
        arrives through the event loop."""
        running = self._running
        if running is not None:
            running.wait()

    def _start(self, token: int, job: Callable) -> None:
        self._running = _submit(self, token, job)

    def _on_done(self, token: int, result, error: str) -> None:
        self._running = None
        if self._pending is not None:
            token, job = self._pending
            self._pending = None
            self._start(token, job)
            return
        if token == self._wanted:
            self._wanted = None
            self.finished.emit(result, error)
