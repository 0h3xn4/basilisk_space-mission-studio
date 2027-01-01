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

"""The app shell's always-visible state (UX/UI Standard, "State is always
visible" and "Target layout"; docs/ux-audit.md U-04, U-06, U-07):

* :class:`TopBar` -- above the work area: the scenario's name, whether it
  has unsaved changes, where it came from (a template, a file or nothing
  yet), the last run, the breadcrumbs, the problem count and the window's
  commands.
* :class:`RunProgressStrip` -- the job in the status bar while a run is
  going (U-19, UI overhaul M2b): what it is doing ("Step 2 of 5: ...",
  "Propagating: day 0.4 of 1"), a progress bar, the time elapsed and an
  estimate of the time left, and **Cancel** (Esc).
* :class:`StatusChip` -- the run state in the status bar (idle, running
  43 %, done, failed, cancelled).
* :class:`MessageBar` -- the status bar itself, its message elided.
* :class:`StatusBarItems` -- permanent status-bar entries: the problem
  count (clicking it opens the Problems panel), the Basilisk version, the
  reference data (clicking it opens the Reference data window), the Earth
  orientation data and the frames runs use. They read local files only,
  never the network.
* :class:`NoScenarioState` -- what a work area shows while no scenario is
  open (the window starts so): why it is empty, and New scenario, Open...
  and Go to Home.
* :class:`DockTitleBar` -- a panel's title bar (Inspector, Problems,
  Calculation): its title, and Float and Close as icon buttons with
  tooltips and accessible names (UI audit UI-39).

Colours come from theme.py's ``QLabel#statusChip[state=...]`` and
``QWidget#topBar`` rules.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QPainter, QPalette
from PySide6.QtWidgets import (QDockWidget, QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSizeGrip,
                               QSizePolicy, QStatusBar, QStyle, QStyleOption, QStylePainter, QToolButton, QVBoxLayout,
                               QWidget)

from .theme import (CONTROL_HEIGHT, DOCK_TITLE_HEIGHT, ICON_SIZE, SPACE, TOP_BAR_COMPACT_BELOW, icon, reduce_motion,
                    set_role)
from .theme.icons import keep_icon
from .widgets import EmptyState

CHIP_STATES = ("idle", "running", "done", "failed", "cancelled", "problems")  # problems: done, results affected
NO_SCENARIO_TITLE = "No scenario open"  # the top bar's name while nothing is open


class StatusChip(QLabel):
    """The run state as a small tag; ``state`` is one of :data:`CHIP_STATES`
    and picks its colours from the theme."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusChip")
        self.set_state("idle", "No run yet")

    @property
    def state(self) -> str:
        return str(self.property("state"))

    def set_state(self, state: str, text: str) -> None:
        if state not in CHIP_STATES:
            raise ValueError(f"unknown status chip state {state!r}")
        self.setProperty("state", state)
        self.setText(text)
        # A changed dynamic property only restyles after a re-polish.
        self.style().unpolish(self)
        self.style().polish(self)


def clock_text(seconds: float) -> str:
    """ "0:07", "12:30", "1:02:05"."""
    seconds = int(max(seconds, 0.0))
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


class MessageBar(QStatusBar):
    """The window's status bar. A message longer than the room beside the
    permanent entries ends in "…" (LK-17): Qt draws it under them, so a
    run's progress cut it in the middle of a word."""

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        message = self.currentMessage()
        entries = [child.x() for child in self.children()
                   if isinstance(child, QWidget) and child.isVisible() and not isinstance(child, QSizeGrip)]
        room = min(entries, default=self.width()) - 2 * SPACE["sm"]  # [px]
        if self.fontMetrics().horizontalAdvance(message) <= room:
            super().paintEvent(event)
            return
        painter = QStylePainter(self)
        option = QStyleOption()
        option.initFrom(self)
        painter.drawPrimitive(QStyle.PrimitiveElement.PE_PanelStatusBar, option)
        painter.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        painter.drawText(QRect(SPACE["sm"] - 2, 0, max(room, 0), self.height()),
                         int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
                         self.fontMetrics().elidedText(message, Qt.TextElideMode.ElideRight, max(room, 0)))


class ElidedLabel(QLabel):
    """One line that ends in "..." when there is no room for all of it,
    instead of holding the window wider; the whole text is its tooltip.

    :meth:`set_variants` gives shorter versions to show, in order, before
    one is cut: a version that leaves out the least needed part reads
    better than the whole text cut in the middle (audit 2026-12 VC-12)."""

    def setText(self, text: str) -> None:  # noqa: N802 -- Qt API name
        super().setText(text)
        self.setToolTip(text)
        self._variants = [text]

    def set_variants(self, texts: list[str]) -> None:
        """The whole text first, then shorter versions; the first that fits
        is shown, else the last, cut."""
        self.setText(texts[0])
        self._variants = list(texts)
        self.update()

    def shown_text(self) -> str:
        """What the label shows at its width now."""
        room = self.contentsRect().width()  # [px]
        metrics = self.fontMetrics()
        variants = getattr(self, "_variants", None) or [self.text()]
        for text in variants:
            if metrics.horizontalAdvance(text) <= room:
                return text
        return metrics.elidedText(variants[-1], Qt.TextElideMode.ElideRight, room)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        return QSize(0, super().minimumSizeHint().height())

    def paintEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        painter = QPainter(self)
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.setFont(self.font())
        room = self.contentsRect()  # inside its margins
        painter.drawText(room, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.shown_text())


_CANCEL_TIP = "Cancel (Esc): the run stops at its next checkpoint and keeps what it has"


class RunProgressStrip(QFrame):
    """A run in progress, under the top bar: phase, progress, elapsed time,
    the time left, and Cancel. Hidden while no run is going.

    The time left is estimated from the fraction done once there is enough
    to go on (2 % and 3 s); before that, and for a run that reports no
    fraction, it says nothing rather than guess."""

    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("runProgressStrip")
        # Its own width in the status bar: the entries that elide give way.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACE["xs"], 0, SPACE["xs"], 0)
        layout.setSpacing(SPACE["sm"])
        # In the status bar beside its other items: the phase gives way first.
        self.phase_label = ElidedLabel()
        self.phase_label.setObjectName("runPhase")
        self.phase_label.setMinimumWidth(80)  # [px] never squeezed out of sight
        # [px] room for a mission sequence step ("Step 1 of 5: Propagate until smallsat-1's next pass over
        # berlin-gs starts" is 431 px; 320 cut it, audit 2026-12 VC-12) while the status bar has it.
        self.phase_label.setMaximumWidth(480)
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)  # the percentage is in the time label and the status chip
        self.bar.setFixedWidth(72)  # [px]
        self.time_label = QLabel()
        self.time_label.setObjectName("runTime")
        self.cancel_button = QPushButton("Cancel")  # its key, Esc, in the tooltip: the status bar is narrow
        self.cancel_button.clicked.connect(self.cancel_requested)
        layout.addWidget(self.phase_label, 1)
        layout.addWidget(self.bar)
        layout.addWidget(self.time_label)
        layout.addWidget(self.cancel_button)
        self._elapsed = QElapsedTimer()
        self._fraction: float | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(500)  # [ms]
        self._timer.timeout.connect(self.refresh_time)
        self._fitted_width = 0
        self.hide()

    def start(self, phase: str, cancellable: bool = True, cancel_note: str = "") -> None:
        """A run starts: ``cancel_note`` says why it cannot be cancelled."""
        self._elapsed.start()
        self._fraction = None
        self.bar.setRange(0, 0)  # busy until a fraction arrives
        self.bar.setVisible(not reduce_motion())  # reduce motion: no moving bar; the time label counts (VC-14)
        self.phase_label.setText(phase)
        self.cancel_button.setEnabled(cancellable)
        self.cancel_button.setText("Cancel")
        self.cancel_button.setToolTip(_CANCEL_TIP if cancellable else cancel_note)
        self.refresh_time()
        self._timer.start()
        self.show()
        self._fit()

    def set_phase(self, text: str) -> None:
        self.phase_label.setText(text)
        self._fit()

    def set_fraction(self, fraction: float) -> None:
        fraction = min(max(float(fraction), 0.0), 1.0)
        self._fraction = fraction
        if self.bar.maximum() == 0:
            self.bar.setRange(0, 100)
            self.bar.setVisible(True)  # a fraction: the bar moves only as the run does
        self.bar.setValue(int(round(fraction * 100)))
        self.refresh_time()

    def set_busy(self) -> None:
        """The fraction is no longer known (a step that takes longer than
        the estimate thought): the bar is busy again and no time left is said."""
        self._fraction = None
        self.bar.setRange(0, 0)
        self.bar.setVisible(not reduce_motion())
        self.refresh_time()

    def cancelling(self) -> None:
        """Cancel was asked for: it takes effect at the next checkpoint."""
        self.cancel_button.setEnabled(False)
        self.cancel_button.setText("Cancelling...")
        self._fit()

    def finish(self) -> None:
        self._timer.stop()
        self.hide()

    def elapsed_s(self) -> float:
        return self._elapsed.elapsed() / 1000.0 if self._elapsed.isValid() else 0.0

    def remaining_s(self) -> float | None:
        """The estimated time left [s], or None when there is too little to go on."""
        elapsed, fraction = self.elapsed_s(), self._fraction
        if fraction is None or fraction < 0.02 or elapsed < 3.0 or fraction >= 1.0:
            return None
        return elapsed * (1.0 - fraction) / fraction

    def refresh_time(self) -> None:
        parts = [f"{clock_text(self.elapsed_s())} elapsed"]
        if self._fraction is not None:
            parts.insert(0, f"{int(round(self._fraction * 100))} %")
        remaining = self.remaining_s()
        if remaining is not None and remaining >= 1.0:  # [s] under a second, "about 0:00 left" says nothing
            parts.append(f"about {clock_text(remaining)} left")
        self.time_label.setText(" · ".join(parts))
        self._fit()

    def _fit(self) -> None:
        """Take the width the text needs now: the status bar lays its
        entries out again only when asked."""
        width = self.sizeHint().width()
        if width != self._fitted_width and self.parentWidget() is not None:
            self._fitted_width = width
            self.updateGeometry()
            layout = self.parentWidget().layout()
            if layout is not None:
                layout.invalidate()


class SteadyToolButton(QToolButton):
    """A tool button as wide as the longest of its ``texts``, whichever it
    shows: the run-mode button, so Run and the search beside it do not
    move when the mode changes (UI audit UI-36)."""

    def __init__(self, texts: list[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.texts = list(texts)

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        hint = super().sizeHint()

        def width(text: str) -> int:  # as Qt measures a tool button's text
            return self.fontMetrics().size(Qt.TextFlag.TextShowMnemonic, text).width()

        widest = max((width(text) for text in self.texts), default=0)
        return QSize(hint.width() - width(self.text()) + widest, hint.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        return self.sizeHint()  # Qt's own is the size hint too: one width whatever the text


class TopBar(QWidget):
    """Scenario name, then the save state (its icon and its words) ·
    last run · source, the breadcrumbs under them; on the right, while the
    scenario has any, its problem count, then the window's commands
    (:meth:`add_commands`). The subtitle elides, its whole text in its
    tooltip."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("topBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACE["md"], SPACE["xs"], SPACE["md"], SPACE["xs"])
        layout.setSpacing(SPACE["md"])
        # Each gives way before the commands do: the window fits 1280 px.
        self.name_label = ElidedLabel()
        self.name_label.setObjectName("topBarName")
        self.detail_label = ElidedLabel()
        self.detail_label.setObjectName("topBarDetail")
        # The save state's own icon, before the subtitle that says it in words (UI audit UI-36).
        self.save_state_icon = QLabel()
        self.save_state_icon.setObjectName("topBarSaveState")
        self.save_state_icon.setFixedSize(ICON_SIZE["ui"], ICON_SIZE["ui"])
        self.save_state_icon.setVisible(False)
        self.breadcrumb_label = ElidedLabel()
        self.breadcrumb_label.setObjectName("topBarBreadcrumbs")
        self.breadcrumb_label.setAccessibleName("Where you are")
        title_row = QHBoxLayout()
        title_row.setSpacing(SPACE["md"])
        title_row.addWidget(self.name_label)
        detail_row = QHBoxLayout()
        detail_row.setSpacing(SPACE["xs"])
        detail_row.addWidget(self.save_state_icon)
        detail_row.addWidget(self.detail_label, 1)
        title_row.addLayout(detail_row, 1)
        left = QVBoxLayout()
        left.setSpacing(0)
        left.addLayout(title_row)
        left.addWidget(self.breadcrumb_label)
        layout.addLayout(left, 1)
        self.commands = QHBoxLayout()
        self.commands.setSpacing(SPACE["xs"])
        layout.addLayout(self.commands)
        self.save_button: QToolButton | None = None
        self.search_button: QToolButton | None = None
        self._dirty = False
        self._source = ""
        self._last_run = ""
        self._run_stale = False  # the run shown is older than the scenario in the editor (audit 2026-12 HF-05)
        self._state = ""

    def add_commands(self, undo: QAction, redo: QAction, save: QAction, run: QAction, mode_button: QWidget,
                     palette: QAction) -> None:
        """The problem count (shown while the scenario has problems), undo
        and redo as icons, Save, Run with its mode beside it, and the
        command palette's search field. Nothing moves when the count shows
        or the mode changes (UI audit UI-36): the count is first, so it
        takes its room from the subtitle, and the mode button has the width
        of its longest mode."""
        self.problems_button = _problems_button("topBarProblems")
        self.commands.addWidget(self.problems_button)
        # Undo, Redo and Save are secondary buttons with an edge and a surface, as the area headers'
        # commands (UI audit B7, UI-11): never frameless words; Run stays the one accent (UI-03).
        self.undo_button = self.redo_button = None
        for action, name in ((undo, "undo-2"), (redo, "redo-2")):
            button = set_role(QToolButton(), variant="secondary")
            button.setDefaultAction(action)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
            keep_icon(button, icon(name, "text.secondary"))
            button.setAccessibleName(action.text().replace("&", ""))
            self.commands.addWidget(button)
            if self.undo_button is None:
                self.undo_button = button
            else:
                self.redo_button = button
        # Not the action's own button: it stays enabled while the scenario is open, and its
        # label is always "Save"; the save state is the subtitle's, with its icon (UI-36).
        self.save_button = set_role(QToolButton(), variant="secondary")
        self.save_button.setObjectName("topBarSave")
        self.save_button.setText("Save")
        self.save_button.setIcon(icon("save", "text.secondary"))
        self.save_button.setToolTip(save.toolTip())
        self.save_button.setAccessibleName("Save")
        self.save_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.save_button.clicked.connect(save.trigger)
        self.commands.addWidget(self.save_button)
        self.commands.addSpacing(SPACE["sm"])
        self.run_button = QToolButton()
        self.run_button.setObjectName("primaryToolButton")
        self.run_button.setDefaultAction(run)
        self.run_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        keep_icon(self.run_button, icon("play", "text.on_accent"))  # the accent icon would vanish on the fill
        self.commands.addWidget(self.run_button)
        self.commands.addWidget(mode_button)
        self.commands.addSpacing(SPACE["sm"])
        self.search_button = QToolButton()
        self.search_button.setObjectName("topBarSearch")
        self._search_texts = (f"Search...  {palette.shortcut().toString()}", palette.shortcut().toString())
        self.search_button.setText(self._search_texts[0])
        self.search_button.setToolTip(palette.toolTip())
        self.search_button.setAccessibleName("Search commands")
        self.search_button.setIcon(icon("search", "text.secondary"))
        self.search_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.search_button.clicked.connect(palette.trigger)
        self.commands.addWidget(self.search_button)
        self.set_problem_counts(0, 0)
        self._refresh_detail()
        self._fit()

    @property
    def compact(self) -> bool:
        """Whether the search field shows its icon and key only (a top bar
        narrower than ``theme.TOP_BAR_COMPACT_BELOW``)."""
        return bool(self.search_button is not None and self.search_button.property("compact"))

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._fit()

    def _fit(self) -> None:
        """The whole search field, or its icon and key on a narrow bar: by
        the bar's width only, so a mode or a problem count never changes it."""
        if self.search_button is None:
            return
        compact = self.width() < TOP_BAR_COMPACT_BELOW
        if compact != self.compact:
            set_role(self.search_button, compact=compact or None)
            self.search_button.setText(self._search_texts[1 if compact else 0])

    def set_problem_counts(self, errors: int, warnings: int) -> None:
        """The scenario's problem count, shown only while it has some."""
        if self.search_button is None:
            return
        _show_problem_counts(self.problems_button, errors, warnings, short=True)
        self.problems_button.setVisible(bool(errors or warnings))

    def set_breadcrumbs(self, parts: list[str]) -> None:
        """Where the window is: "Scenario › Spacecraft › sat-1"."""
        self.breadcrumb_label.setText(" › ".join(part for part in parts if part))

    def set_scenario(self, name: str, dirty: bool, source: str) -> None:
        """``source``: "template 22", a file name, or "" for a new scenario."""
        self._nothing_open = False
        self.name_label.setText(name or "Untitled scenario")
        self._dirty, self._source = dirty, source
        self._refresh_detail()

    def set_nothing_open(self) -> None:
        """No scenario is open (the window starts so): the bar says so."""
        self._nothing_open = True
        self.name_label.setText(NO_SCENARIO_TITLE)
        self._dirty, self._source = False, ""
        self._refresh_detail()

    @property
    def last_run(self) -> str:
        """The run part of the detail line ("" when there is none)."""
        return self._last_run

    def set_last_run(self, text: str) -> None:
        self._last_run = text
        self._refresh_detail()

    def set_run_stale(self, stale: bool) -> None:
        """The run shown is from an earlier version of the scenario: the
        run part says so (audit 2026-12 HF-05)."""
        if stale != self._run_stale:
            self._run_stale = stale
            self._refresh_detail()

    @property
    def save_state(self) -> str:
        """ "Unsaved changes", "Unchanged", "Saved", "Not saved yet", or ""
        while nothing is open."""
        return self._state

    def _refresh_detail(self) -> None:
        if getattr(self, "_nothing_open", False):
            self.detail_label.setText("Start one on Home: a new scenario, a file or a template")
            self._show_state("")
            if self.save_button is not None:
                self.save_button.setEnabled(False)
            return
        if self.save_button is not None:
            self.save_button.setEnabled(True)
        if self._dirty:
            state = "Unsaved changes"
        elif self._source.startswith("template "):
            state = "Unchanged"  # a template as shipped: nothing of the user's to save yet
        elif self._source:
            state = "Saved"
        else:
            state = "Not saved yet"
        # The run state before the source: on a narrow bar the end elides, and
        # which run is shown matters more than the file (audit 2026-12 HF-17).
        run = ((self._last_run or "not run yet")
               + (" (older than the scenario)" if self._run_stale and self._last_run else ""))
        parts = [state, run]
        if self._source:
            parts.append(f"from {self._source}")
        # Short of room it leaves out the source, then the save state (its
        # icon still shows it), before it cuts the run state (VC-12: at 150 %
        # it read "Unchanged · Run ...").
        self.detail_label.set_variants([" · ".join(parts), f"{state} · {run}", run])
        self._show_state(state)

    # The save state's icon: a dot for changes to save, a tick for nothing to save, a new file for a
    # scenario never saved. Muted: the state is not a status (design rule 1).
    _STATE_ICONS = {"Unsaved changes": "circle-dot", "Unchanged": "circle-check", "Saved": "circle-check",
                    "Not saved yet": "file-plus"}

    def _show_state(self, state: str) -> None:
        self._state = state
        self.save_state_icon.setVisible(bool(state))
        self.save_state_icon.setAccessibleName(state)
        self.save_state_icon.setToolTip(state)
        if state:
            size = ICON_SIZE["ui"]
            self.save_state_icon.setPixmap(icon(self._STATE_ICONS[state], "text.secondary").pixmap(size, size))


def source_of(path: Path | None, templates_dir: Path) -> str:
    """How the top bar names where a scenario came from."""
    if path is None:
        return ""
    if path.parent.resolve() == templates_dir.resolve():
        number = path.name.split("_", 1)[0]
        return f"template {number}" if number.isdigit() else path.name
    return path.name


_DATA_BUTTON_TIP = "Reference data: open the Reference data window (Tools › Reference Data...)"


class StatusBarItems:
    """The permanent status-bar entries. :meth:`refresh` re-reads local
    files only; the window calls it at start-up, after the reference
    data panel changes something and when a run starts."""

    def __init__(self, parent: QWidget) -> None:
        self.problems_button = _problems_button("statusProblems", parent)
        self.basilisk_label = QLabel(parent)
        self.basilisk_label.setObjectName("statusItem")
        self.data_button = QToolButton(parent)
        self.data_button.setObjectName("statusDataButton")
        self.data_button.setAutoRaise(True)
        self.data_button.setToolTip(_DATA_BUTTON_TIP)
        # The two longest entries give way while a run's job shares the bar;
        # their tooltips have all of it.
        self.earth_orientation_label = ElidedLabel(parent)
        self.earth_orientation_label.setObjectName("statusItem")
        self.earth_orientation_label.setMinimumWidth(48)  # [px]
        self.frames_label = ElidedLabel(parent)
        self.frames_label.setObjectName("statusItem")
        self.frames_label.setMinimumWidth(48)  # [px]
        items = (self.problems_button, self.basilisk_label, self.data_button, self.earth_orientation_label,
                 self.frames_label)
        # A thin rule between entries: side by side they read as one line.
        separated = [items[0]]
        self._separators = {}
        for item in items[1:]:
            separator = _separator(parent)
            self._separators[item] = separator
            separated += [separator, item]
        self.widgets = tuple(separated)
        self._items = items
        # Calm by default (the owner, 2026-11-12): an entry that is only
        # "all is well" (Basilisk qualified, reference data OK, Earth
        # orientation installed) is shown only with all details (View >
        # Status bar: all details); one that needs attention always is, and
        # so are the frames (audit 2026-12 HF-17). Each tooltip says the rest.
        self.details = False
        self._needs_attention: set = set()
        # The problem count means nothing while no scenario is open (UI audit B8): it is hidden then.
        self.scenario_open = True

    def set_scenario_open(self, is_open: bool) -> None:
        """Show the entries about the scenario (the problem count) only
        while one is open."""
        self.scenario_open = bool(is_open)
        self._apply_visibility()

    def set_details(self, shown: bool) -> None:
        """Show every entry (True), or only those that need attention."""
        self.details = bool(shown)
        self._apply_visibility()

    def _apply_visibility(self) -> None:
        shown_before = False
        for item in self._items:
            if item is self.problems_button:
                visible = self.scenario_open
            elif item is self.frames_label:
                visible = True  # the frames and time system of every number: always in view (audit 2026-12 HF-17)
            else:
                visible = self.details or item in self._needs_attention
            item.setVisible(visible)
            if item in self._separators:
                self._separators[item].setVisible(visible and shown_before)
            shown_before = shown_before or visible

    def _attention(self, item: QWidget, needs: bool) -> None:
        if needs:
            self._needs_attention.add(item)
        else:
            self._needs_attention.discard(item)

    @property
    def data_clicked(self) -> Signal:
        return self.data_button.clicked

    @property
    def problems_clicked(self) -> Signal:
        return self.problems_button.clicked

    def set_problem_counts(self, errors: int, warnings: int) -> None:
        _show_problem_counts(self.problems_button, errors, warnings)

    def show_data_read_failure(self, message: str) -> None:
        """The reference data files could not be read (audit G10): the
        button says so and opens the panel, which has Retry."""
        self.data_button.setText("Reference data: not read")
        self.data_button.setToolTip(f"Could not read the reference data files: {message}. "
                                    "Open Reference data to retry.")
        self.data_button.setProperty("state", "warning")
        _repolish(self.data_button)
        self._attention(self.data_button, True)
        self._apply_visibility()

    def show_fetching(self) -> None:
        """A reference-data fetch runs (audit 2026-12 UX-07): the data
        entry says so, and always shows, until :meth:`refresh` reads the
        files again after it."""
        self.data_button.setText("Reference data: fetching...")
        self.data_button.setToolTip("Fetching reference data. " + _DATA_BUTTON_TIP)
        self.data_button.setProperty("state", "")
        _repolish(self.data_button)
        self._attention(self.data_button, True)
        self._apply_visibility()

    def refresh(self, files: list | None = None, basilisk_version: str | None = None) -> None:
        """Read Earth orientation again, and the reference data inventory
        and the Basilisk version unless given (``files``; a version read
        elsewhere, which spares importing Basilisk here)."""
        from .. import dependencies
        from ..engine import earth_orientation, reference_data

        version = dependencies.basilisk_version() if basilisk_version is None else basilisk_version
        note = dependencies.basilisk_check(version)
        if version is None:
            self.basilisk_label.setText("Basilisk not installed")
        else:
            self.basilisk_label.setText(f"Basilisk {version}" + (" (not qualified)" if note else ""))
        self.basilisk_label.setProperty("state", "warning" if note else "")
        self.basilisk_label.setToolTip(note or f"The qualified Basilisk release, "
                                               f"{dependencies.QUALIFIED_BASILISK_VERSION}")
        _repolish(self.basilisk_label)

        files = reference_data.inventory() if files is None else files
        problems = [f for f in files if reference_data.needs_attention(f)]
        self.data_button.setText(f"Reference data: {len(problems)} of {len(files)} need attention" if problems
                                 else f"Reference data: all {len(files)} OK")
        self.data_button.setProperty("state", "warning" if problems else "")
        self.data_button.setToolTip(_DATA_BUTTON_TIP)
        _repolish(self.data_button)
        self._attention(self.basilisk_label, bool(note) or version is None)
        self._attention(self.data_button, bool(problems))

        kernels = earth_orientation.installed()
        until = earth_orientation.high_accuracy_until(kernels) if kernels else None
        if not kernels:
            self.earth_orientation_label.setText(
                f"Earth orientation: none ({earth_orientation.FALLBACK_EARTH_FRAME})")
        elif until is not None:
            self.earth_orientation_label.setText(f"Earth orientation: high accuracy to {until:%Y-%m-%d}")
        else:
            self.earth_orientation_label.setText("Earth orientation: installed")
        earth_fixed = earth_orientation.EARTH_FIXED_FRAME if kernels else earth_orientation.FALLBACK_EARTH_FRAME
        self.frames_label.setText(f"Frames: EME2000 · {earth_fixed} · UTC")
        self.frames_label.setToolTip(f"{self.frames_label.text()}\n{_FRAMES_TIP}")
        self._attention(self.earth_orientation_label, not kernels)
        self._apply_visibility()


_FRAMES_TIP = ("Inertial frame of orbits and results; Earth-fixed frame of ground stations; the time system "
               "of every date shown")


def _problems_button(name: str, parent: QWidget | None = None) -> QToolButton:
    button = QToolButton(parent)
    button.setObjectName(name)
    button.setAutoRaise(True)
    button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    button.setToolTip("Open the Problems panel (Ctrl+J)")
    return button


def _show_problem_counts(button: QToolButton, errors: int, warnings: int, short: bool = False) -> None:
    """ "1 error · 2 warnings" ("3", short) with the icon of the worst;
    colour is never the only sign (design rule 1)."""
    parts = [f"{errors} error{'s' if errors != 1 else ''}"] if errors else []
    if warnings:
        parts.append(f"{warnings} warning{'s' if warnings != 1 else ''}")
    if short:
        button.setText(str(errors + warnings) if parts else "")
    else:
        button.setText(" · ".join(parts) if parts else "No problems")
    button.setAccessibleName(" · ".join(parts) if parts else "No problems")
    name, ink = (("octagon-alert", "status.critical") if errors else
                 ("triangle-alert", "status.caution") if warnings else ("circle-check", "text.secondary"))
    button.setIcon(icon(name, ink))
    button.setProperty("state", "error" if errors else "warning" if warnings else "")
    _repolish(button)


def _repolish(widget: QWidget) -> None:
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def _separator(parent: QWidget) -> QFrame:
    rule = QFrame(parent)
    rule.setObjectName("statusSeparator")
    rule.setFrameShape(QFrame.Shape.VLine)
    rule.setFixedWidth(9)  # [px] the rule and a little room either side
    return rule


class NoScenarioState(EmptyState):
    """A work area while no scenario is open: why it is empty, and the
    actions that open one (New scenario, the primary one; Open...; Go to
    Home, where the templates and recent files are). The one empty state
    of the GUI (UI audit UI-15), with two more buttons."""

    new_requested = Signal()
    open_requested = Signal()
    home_requested = Signal()

    def __init__(self, area_label: str, parent: QWidget | None = None) -> None:
        super().__init__("No scenario is open", f"{area_label} works on an open scenario. Start one on Home: a new "
                         "scenario, a saved file or a template.", "New scenario", primary=True, parent=parent)
        self.setObjectName("noScenarioState")
        self.new_button = self.button
        self.new_button.setIcon(icon("file-plus", "text.on_accent"))
        self.open_button = self.add_action("Open...")
        self.open_button.setIcon(icon("folder-open", "text.secondary"))
        self.home_button = self.add_action("Go to Home")
        self.home_button.setIcon(icon("house", "text.secondary"))
        for button, signal in ((self.new_button, self.new_requested), (self.open_button, self.open_requested),
                               (self.home_button, self.home_requested)):
            button.clicked.connect(signal)


class DockTitleBar(QWidget):
    """A panel's title bar (UI audit UI-39): its title, then **Float** (or
    **Dock**, while it floats) and **Close** as icon buttons of the
    interface size (``theme.ICON_SIZE["ui"]`` on compact buttons), each
    with a tooltip and an accessible name that name the panel ("Float
    Inspector", "Close Inspector"). Tab reaches them. They replace Qt's
    own 10 px buttons, which had neither. A drag or a double-click on the
    title still moves or floats the panel: the bar leaves those mouse
    events to the dock."""

    _FLOAT_ICON, _DOCK_ICON = "external-link", "square-arrow-down-left"  # as a view's own window (gui.breakout)

    def __init__(self, dock: QDockWidget, name: str) -> None:
        super().__init__(dock)
        self.setObjectName("dockTitleBar")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # its surface from the style sheet
        self.setFixedHeight(DOCK_TITLE_HEIGHT)
        self._dock = dock
        self.name = name
        self._keys = ""
        layout = QHBoxLayout(self)
        layout.setContentsMargins(SPACE["sm"], 0, SPACE["xs"], 0)
        layout.setSpacing(SPACE["xs"])
        self.title_label = QLabel(dock.windowTitle())
        self.title_label.setObjectName("dockTitle")
        layout.addWidget(self.title_label, 1)
        self.float_button = self._button()
        self.float_button.clicked.connect(self._toggle_floating)
        self.close_button = self._button()
        self.close_button.setIcon(icon("x", "text.secondary"))
        self.close_button.clicked.connect(dock.close)
        layout.addWidget(self.float_button)
        layout.addWidget(self.close_button)
        dock.windowTitleChanged.connect(self.title_label.setText)
        dock.topLevelChanged.connect(self._show_state)
        dock.featuresChanged.connect(self._show_state)
        self._show_state()

    def _button(self) -> QToolButton:
        button = QToolButton()
        button.setObjectName("dockTitleButton")
        button.setAutoRaise(True)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setIconSize(QSize(ICON_SIZE["ui"], ICON_SIZE["ui"]))
        button.setFixedSize(CONTROL_HEIGHT["compact"], CONTROL_HEIGHT["compact"])
        button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)  # Tab reaches it, as any button
        return button

    def set_keys(self, keys: str) -> None:
        """The shortcut that shows and hides the panel, named in Close's tooltip."""
        self._keys = keys
        self._show_state()

    def _toggle_floating(self) -> None:
        self._dock.setFloating(not self._dock.isFloating())

    def _show_state(self, *_args) -> None:
        features = self._dock.features()
        floating = self._dock.isFloating()
        float_text = f"Dock {self.name}" if floating else f"Float {self.name}"
        self.float_button.setIcon(icon(self._DOCK_ICON if floating else self._FLOAT_ICON, "text.secondary"))
        self.float_button.setToolTip(f"{float_text}: back in the main window" if floating
                                     else f"{float_text}: in a window of its own")
        self.float_button.setAccessibleName(float_text)
        self.float_button.setVisible(bool(features & QDockWidget.DockWidgetFeature.DockWidgetFloatable))
        close_text = f"Close {self.name}"
        self.close_button.setToolTip(f"{close_text} ({self._keys})" if self._keys else close_text)
        self.close_button.setAccessibleName(close_text)
        self.close_button.setVisible(bool(features & QDockWidget.DockWidgetFeature.DockWidgetClosable))
