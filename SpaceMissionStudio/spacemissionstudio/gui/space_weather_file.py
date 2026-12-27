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

"""Scenario › Environment: the space-weather file the run will read, before
the run (decision FA-12), as the command line's ``spaceweather-resolve``
finds it.

Beside the space-weather source the page shows the CSV that Basilisk's
``spaceWeatherData`` will load (with its first and last day), the real
data file it is made from (with the days that file covers), the MSFC
prediction when the run needs one, and the resolver's notes. It is
:func:`engine.spaceweather.resolve_for`, the command line's own call, for
the epoch and duration of the scenario: the same file as
``spaceweather-resolve`` names.

The resolver reads the data file and can write the CSV into the cache, so
it runs in a worker thread, 250 ms after the last change of the source,
the files, the solar activity, the duration or the epoch (design rule 6),
and only while the page is shown. A worker still running when the page
is rebuilt (an undo, a new scenario) ends on its own; its answer goes
nowhere.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .native_pages import Readout
from .theme import SPACE
from .value_sheet import NoteList, ValueSheet
from .widgets import layout_item_widget

DEBOUNCE_MS = 250  # [ms] after the last change, the file is found again (design rule 6)
TITLE = "The space-weather file the run reads"
NAME_WIDTH_PX = 280  # [px] a longer file name is cut in its middle (its tooltip has it whole)
_WORKERS: set = set()  # the threads running, kept until each ends (not a widget's child)


@dataclass
class Resolution:
    """What the worker found: the rows, the notes and the problems."""

    rows: list = field(default_factory=list)  # (name, value, unit)
    tips: list = field(default_factory=list)  # a tooltip per row (the full path)
    notes: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    path: Path | None = None  # the CSV the run reads


def _csv_days(path: Path) -> tuple[str, str]:
    """The first and the last DATE of the CSV handed to Basilisk."""
    with Path(path).open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.reader(stream) if row]
    return (rows[1][0], rows[-1][0]) if len(rows) > 1 else ("", "")


def resolve(space_weather, epoch_utc: str, duration_days: float, config_file: str | None = None,
            base_dir: Path | None = None, drag: bool = True) -> Resolution:
    """The file a run of ``epoch_utc`` for ``duration_days`` reads with
    ``space_weather`` (a ``SpaceWeatherConfig``), as
    ``spaceweather-resolve`` finds it; the project configuration file
    ``config_file`` (relative to ``base_dir``) gives the parameters,
    ``drag`` says whether a spacecraft has drag on. Reads files: call it in
    a worker."""
    from types import SimpleNamespace

    from ..config import files as config_files
    from ..engine import spaceweather as sw
    from ..schema.epochs import parse_epoch_utc
    from ..schema.scenario import SPACE_WEATHER_ATMOSPHERE_MODELS

    found = Resolution()
    scenario = SimpleNamespace(config_file=config_file, configuration=None)  # what the parameters are read from
    config_files.attach(scenario, base_dir)
    if space_weather.atmosphere_model not in SPACE_WEATHER_ATMOSPHERE_MODELS:
        found.notes.append(f"The atmosphere model is {space_weather.atmosphere_model}: only NRLMSISE-00 and "
                           "Jacchia-Roberts read space weather, so the run reads no space-weather file.")
        return found
    try:
        start = parse_epoch_utc(epoch_utc)
    except (TypeError, ValueError) as exc:
        found.problems.append(f"The epoch is not valid, so the run's days are not known: {exc}")
        return found
    end = start + timedelta(days=duration_days)
    try:
        resolved = sw.resolve_for(space_weather, start, end, scenario=scenario)
        first, last = _csv_days(resolved.path)
        data = sw.load_celestrak(resolved.data_file)
    except Exception as exc:  # noqa: BLE001 -- shown on the page: a run would stop on it too
        found.problems.append(f"The run cannot read space weather: {exc}")
        return found
    found.path = Path(resolved.path)
    found.rows = [("File the run reads", Path(resolved.path).name, ""),
                  ("Its days", f"{first} to {last}", "UTC"),
                  ("Made from", Path(resolved.data_file).name, ""),
                  ("That file's days", f"{data.first_date:%Y-%m-%d} to {data.last_date:%Y-%m-%d}", "UTC"),
                  ("MSFC prediction", Path(resolved.forecast_file).name if resolved.forecast_file else "not used", "")]
    found.tips = [str(resolved.path), "The run's days and 10 days on each side (NRLMSISE-00 reads the days before)",
                  str(resolved.data_file), "Observed days, then CelesTrak's forecast",
                  str(resolved.forecast_file) if resolved.forecast_file else "The run's days are all in the data file"]
    if not drag:
        found.notes.append("No spacecraft has drag on: the run reads this file only when one has.")
    found.notes += [str(warning) for warning in resolved.warnings]
    return found


class _Worker(QThread):
    done = Signal(object, object)  # the inputs it resolved, the Resolution

    def __init__(self, inputs: tuple) -> None:
        super().__init__()
        self.inputs = inputs

    def run(self) -> None:
        try:
            found = resolve(*self.inputs)
        except Exception as exc:  # noqa: BLE001 -- never a crashed thread
            found = Resolution(problems=[f"The space-weather file could not be found: {exc}"])
        self.done.emit(self.inputs, found)


class _Finder:
    """Finds the file again after a change (module docstring). ``inputs``
    gives :func:`resolve`'s arguments now (``(space_weather, epoch_utc,
    duration_days, config_file, base_dir, drag)``), or None while they are
    not known; :meth:`refresh` asks again."""

    def _start_up(self) -> None:
        self._inputs = None  # a callable: the inputs now
        self._shown_for = None  # the inputs of the answer shown
        self._worker: _Worker | None = None
        self._stale = True
        self.resolution: Resolution | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DEBOUNCE_MS)
        self._timer.timeout.connect(self._start)

    def _on_screen(self) -> bool:
        raise NotImplementedError

    def _show(self, found: Resolution | None) -> None:
        """What was found; None: a first answer is on its way."""
        raise NotImplementedError

    def set_inputs(self, inputs) -> None:
        """``inputs()`` gives what the run would use (module docstring)."""
        self._inputs = inputs
        self.refresh()

    def refresh(self, *_args) -> None:
        """A change: the file is found again 250 ms after the last one, while
        the view is shown (else when it is next shown)."""
        self._stale = True
        if self._on_screen():
            self._timer.start()

    def _shown(self) -> None:
        """The view is on the screen now."""
        if self._stale:
            self._timer.start()

    def _start(self) -> None:
        if self._inputs is None:
            return
        try:
            inputs = self._inputs()
        except Exception:  # noqa: BLE001 -- a field not valid yet: the Problems panel says why
            inputs = None
        if inputs is None:
            return
        if self._worker is not None:  # one at a time: the next starts when it ends
            self._timer.start()
            return
        self._stale = False
        if inputs == self._shown_for:
            return
        if self.resolution is None:
            self._show(None)
        worker = self._worker = _Worker(inputs)
        worker.done.connect(self._on_done)
        _WORKERS.add(worker)
        worker.finished.connect(lambda: _WORKERS.discard(worker))
        worker.start()

    def _on_done(self, inputs, found: Resolution) -> None:
        worker, self._worker = self._worker, None
        if worker is not None:
            worker.wait()
        self._shown_for, self.resolution = inputs, found
        self._show(found)
        self.resolved.emit()

    @property
    def busy(self) -> bool:
        """A change waits for its answer (the debounce, or the worker)."""
        return self._timer.isActive() or self._worker is not None

    def wait(self, timeout_ms: int = 30000) -> None:
        """Wait for the answer of the last change (for tests)."""
        from PySide6.QtCore import QCoreApplication, QElapsedTimer

        clock = QElapsedTimer()
        clock.start()
        while self.busy and clock.elapsed() < timeout_ms:
            if self._timer.isActive():
                self._timer.stop()
                self._start()
            if self._worker is not None:
                self._worker.wait(100)
            QCoreApplication.processEvents()


class SpaceWeatherFileView(_Finder, QWidget):
    """The sheet of :func:`resolve` (module docstring)."""

    resolved = Signal()  # a new answer is shown (for tests)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("spaceWeatherFile")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["sm"], 0, 0)
        layout.setSpacing(SPACE["xs"])
        self.sheet = ValueSheet(TITLE, empty="Finding the file...",
                                note="As 'spacemissionstudio spaceweather-resolve' finds it, for the epoch and "
                                     "the duration of the scenario.")
        # The note wraps: on one line it set the Environment page's least width to the room the Inspector
        # leaves at 1280 x 720, so a wider font scrolled the page sideways (audit 2026-12 VC-01).
        self.sheet.note_label.setWordWrap(True)
        layout.addWidget(self.sheet)
        self.notes = NoteList("note")
        layout.addWidget(self.notes)
        self.problems = NoteList("warning")
        layout.addWidget(self.problems)
        self._start_up()
        self.setVisible(False)  # until it is given its inputs

    def set_inputs(self, inputs) -> None:
        self.setVisible(inputs is not None)
        super().set_inputs(inputs)

    def place(self) -> QWidget:
        """What is on the page."""
        return self

    def _on_screen(self) -> bool:
        return self.isVisibleTo(self.window()) and self.window().isVisible()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self._shown()

    def _show(self, found: Resolution | None) -> None:
        if found is None:
            self.sheet.set_rows([])
            return
        self.sheet.set_rows(found.rows, found.tips)
        self._elide_names()
        self.sheet.empty_label.setVisible(False)
        self.notes.set_notes(found.notes)
        self.problems.set_notes(found.problems)

    def _elide_names(self) -> None:
        """A file name longer than :data:`NAME_WIDTH_PX` is cut in its middle
        (the cache's names run to 80 characters): the form never grows wider
        than the page. The tooltip holds the whole path."""
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QFontMetrics

        for index, (_name, value, _unit) in enumerate(self.sheet.rows):
            label = layout_item_widget(self.sheet.grid, index, 1)
            if label is not None:
                label.setText(QFontMetrics(label.font()).elidedText(value, Qt.TextElideMode.ElideMiddle, NAME_WIDTH_PX))


class NativeSpaceWeatherFile(_Finder, QObject):
    """The same on the C++ page Environment, ``page`` (a
    :class:`native_pages.NativePage`)."""

    resolved = Signal()  # a new answer is shown (for tests)

    def __init__(self, page) -> None:
        super().__init__(page)
        self._page = page
        self.sheet = Readout(page, "space-weather file")
        self.notes, self.problems = Readout(page, "space-weather notes"), Readout(page, "space-weather problems")
        self._start_up()
        page.shown.connect(self._shown)
        self.place().hide()  # until it is given its inputs

    def set_inputs(self, inputs) -> None:
        self.place().setVisible(inputs is not None)
        super().set_inputs(inputs)

    def isVisible(self) -> bool:  # noqa: N802 -- as the widget above
        return self.place().isVisible()

    def place(self) -> QWidget:
        """What is on the page."""
        return self._page.field("space-weather file")

    def _on_screen(self) -> bool:
        return self._page.isVisible()

    def _show(self, found: Resolution | None) -> None:
        if found is not None:
            self._page.tell({
                "space-weather file": [[*row, tip] for row, tip in zip(found.rows, found.tips, strict=True)],
                "space-weather notes": found.notes, "space-weather problems": found.problems})
