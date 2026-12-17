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
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QThreadPool, Signal

# Above this many triangles a model is drawn, checked and measured in a worker: a 200 000-triangle model
# takes about 0.1 s to draw as a figure and 0.07 s to write as JSON, beyond design rule 6's 50 ms.
BACKGROUND_TRIANGLES = 50_000  # [-]


def triangle_count(derived) -> int:
    """The triangles of a derived model's parts."""
    return sum(len(part.mesh.triangles) for part in derived.parts if part.mesh is not None)


class _Relay(QObject):
    """Carries a job's result to the GUI thread: the worker emits this
    object's signal, never its owner's, which may be deleted meanwhile
    (as ``monte_carlo_insight._Relay``)."""

    done = Signal(object)  # (token, result, error)


def _run(relay: _Relay, token: int, job: Callable) -> None:
    try:
        result, error = job(), ""
    except Exception as exc:  # noqa: BLE001 -- said in the editor, never a crash of the window
        result, error = None, f"{type(exc).__name__}: {exc}"
    relay.done.emit((token, result, error))


class SerialWorker(QObject):
    """Runs one job at a time in a thread of its own. A job asked for
    while another runs waits, and a newer one replaces it: only the
    newest job's result is wanted. ``finished(result, error)`` arrives on
    the GUI thread for the newest job (``error`` "" when it worked, else
    its text and ``result`` None), unless :meth:`cancel` came after it.
    The pool waits for its job when it is deleted, so a closed editor
    never leaves a thread running."""

    finished = Signal(object, str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._relay = _Relay()
        self._relay.done.connect(self._on_done)  # queued: emitted in the worker
        self._running = False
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
        if self._running:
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
        """Until the running job is done (tests, closing). Its result
        still arrives through the event loop."""
        self._pool.waitForDone()

    def _start(self, token: int, job: Callable) -> None:
        self._running = True
        relay = self._relay
        self._pool.start(lambda: _run(relay, token, job))

    def _on_done(self, done: tuple) -> None:
        token, result, error = done
        self._running = False
        if self._pending is not None:
            token, job = self._pending
            self._pending = None
            self._start(token, job)
            return
        if token == self._wanted:
            self._wanted = None
            self.finished.emit(result, error)
