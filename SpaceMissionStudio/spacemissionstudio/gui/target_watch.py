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
"""When the cameras see the targets, for the 3D View, the map and the
Timeline (decisions FOV-6 and FOV-7).

:class:`TargetWatch` holds the targets of the scenario as it is edited now
and looks for them in the run shown (``analyses.target_views``), in one
worker. A live run's new frames add to what was found; other targets, or
another run, start again. ``changed`` says that there are other targets or
views; the window's thread only reads the lists.
"""

from __future__ import annotations

import copy
import logging
import threading
from dataclasses import dataclass

from PySide6.QtCore import QObject, QThreadPool, Signal

from ..analyses import target_views
from ..engine import events

_logger = logging.getLogger(__name__)


@dataclass(eq=False)
class _Job:
    section: object  # the scenario's operations section
    targets_token: int
    run_token: int
    run: tuple | None = None  # (scenario, result) of a finished run
    scene: object = None  # ... or a live run's scene so far


class TargetWatch(QObject):
    """The targets, and the times a camera had each in view."""

    changed = Signal()
    events_changed = Signal(list)  # the Timeline's events
    _done = Signal(object, object, object)  # from the worker: the job, the targets, their views (None: it failed)

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.targets: list[target_views.GroundTarget] = []
        self.views: list[target_views.View] = []
        self._section = None
        self._texts: tuple = ()  # what the targets are, to see an edit of something else
        self._run: tuple | None = None
        self._scene = None
        self._tokens = [0, 0]  # of the targets, of the run
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._busy: _Job | None = None
        self._pending: _Job | None = None
        self._cancel = threading.Event()
        self._found: tuple | None = None  # the worker's: (tokens, TargetViews)
        self._done.connect(self._on_done)

    # -- what to watch ----------------------------------------------------------------
    def set_section(self, section) -> None:
        """The operations section as it is now (None: the scenario has none)."""
        texts = tuple(repr(target) for target in section.targets) if section is not None else ()
        if texts == self._texts:
            return
        self._section, self._texts = section, texts
        self._tokens[0] += 1
        self._ask(other=True)

    def set_run(self, scenario, result) -> None:
        """A finished run; ``None`` for both: no run."""
        run = (scenario, result) if scenario is not None and result is not None else None
        if run is None and self._run is None and self._scene is None:
            return
        self._run, self._scene = run, None
        self._tokens[1] += 1
        self._ask(other=True)

    def set_scene(self, scene, first: bool = False) -> None:
        """A live run's scene so far; ``first``: another run's."""
        self._run, self._scene = None, scene
        if first:
            self._tokens[1] += 1
        self._ask(other=first)

    def is_idle(self) -> bool:
        return self._busy is None and self._pending is None

    def wait(self) -> None:
        """Until the worker is idle (closing the window)."""
        self._pending = None
        self._cancel.set()
        self._pool.waitForDone()

    # -- the worker -------------------------------------------------------------------
    def _ask(self, other: bool) -> None:
        job = _Job(self._section, *self._tokens, run=self._run, scene=self._scene)
        if self._busy is not None:
            self._pending = job  # the newest wins
            if other:
                self._cancel.set()
            return
        self._start(job)

    def _start(self, job: _Job) -> None:
        self._busy = job
        self._cancel = cancel = threading.Event()
        self._pool.start(lambda: self._look(job, cancel))

    def _look(self, job: _Job, cancel: threading.Event) -> None:
        targets, views = [], None
        try:
            tokens = (job.targets_token, job.run_token)
            if self._found is None or self._found[0] != tokens:
                self._found = (tokens, target_views.TargetViews(target_views.ground_targets(job.section)))
            found = self._found[1]
            targets = found.targets
            if job.scene is not None:
                found.extend(job.scene, cancel.is_set)
            elif job.run is not None and not found.frames:
                target_views.add_run(found, *job.run, cancel.is_set)
            if cancel.is_set():
                self._found = None
            views = sorted((copy.copy(view) for view in found.views), key=lambda view: (view.start_s, view.target))
        except Exception:  # noqa: BLE001 -- logged; the view and the map go on without the targets' times
            _logger.exception("Looking for the targets in the run failed")
            self._found = None
        try:
            self._done.emit(job, targets, views)
        except RuntimeError:  # the window was closed meanwhile
            pass

    def _on_done(self, job: _Job, targets: list, views: list | None) -> None:
        self._busy = None
        if [job.targets_token, job.run_token] == self._tokens:
            self.targets, self.views = targets, views or []
            self.changed.emit()
            self.events_changed.emit(self.events())
        if self._pending is not None:
            job, self._pending = self._pending, None
            self._start(job)

    # -- for those who show them --------------------------------------------------------
    def events(self) -> list[events.Event]:
        """The Timeline's, of a finished run (the Timeline shows no other)."""
        if self._run is None:
            return []
        return [events.Event(events.TARGET_SEEN, view.spacecraft, view.start_s, view.end_s,
                             f"{view.target} in view", detail=f"field of view of {view.camera}")
                for view in self.views]

    def payload(self, targets: list, picked: str | None = None) -> dict:
        """What the C++ view draws (its ``setTargets``) for ``targets``."""
        views: dict[str, list] = {}
        for view in self.views:
            views.setdefault(view.target, []).append([view.start_s, view.end_s])
        return {"targets": [{"name": target.name, "p": target.points_km[0].tolist(), "picked": target.name == picked,
                             "corners": [] if target.corners_km is None else target.corners_km.tolist(),
                             "views": views.get(target.name, [])} for target in targets]}


def seen_at(views: list[target_views.View], before_s: float, now_s: float) -> tuple[set[str], set[str]]:
    """The names of the targets in view at ``now_s`` [s] or on the way to
    it from the frame before, and of those that a camera has seen by then."""
    covered = {view.target for view in views if view.start_s <= now_s}
    in_view = {view.target for view in views
               if view.start_s <= now_s and (view.end_s >= now_s or view.end_s > before_s)}
    return in_view, covered
