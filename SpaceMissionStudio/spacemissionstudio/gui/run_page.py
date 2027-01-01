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

"""Run › Run (UI overhaul M5b): what the next run uses, for the mode
chosen, on one page instead of menus and dialogs.

- Single: Live plot; Show in 3D View while running, and its pace
  (remembered per user).
- Monte Carlo: the archive folder, remembered per scenario.
- SIL: the spacecraft whose flight software runs, and the run's options
  (the SIL dialog's form, embedded), remembered per scenario and
  spacecraft once a run starts (review FSW-UX-14, slice SW-09).
- Debug run: the run's controls (Continue, Pause, Step, Run to) and the
  Inspect panel (``inspect_panel``): messages, states, watches and
  breakpoints at a stop (transparency R5).
- Single and SIL: the ground link of the run (:mod:`.ground_link_section`),
  and while such a run goes on, what the link does (:mod:`.ground_link_view`).
- Single: a run with NASA cFS (:mod:`.cfs_section`), and what its link does
  (:mod:`.cfs_view`).

The mode is chosen beside the top bar's Run, the one place to choose it
(audit 2026-12 UX-12); the page names it. The main window owns the run;
this page only holds the choices it reads.
"""

from __future__ import annotations

from pathlib import Path
from collections.abc import Callable

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout,
                               QWidget)

from ..engine.live_view import PACING
from .cfs_section import MODES as CFS_MODES
from .cfs_section import CfsSection
from .cfs_view import CfsLive
from .ground_link_section import MODES as LINK_MODES
from .ground_link_section import GroundLinkSection
from .ground_link_view import GroundLinkLive
from .page_tree import embed_dialog
from .shell import INSET_INSIDE
from .theme import CONTENT_MAX_WIDTH_PX, PAGE_INSET, SPACE, set_role
from .widgets import ComboBox, NumberField, finish_form, set_off_reason

_LIVE_VIEW_KEY = "run/live_3d"  # QSettings: Show in 3D View while running
_LIVE_PACING_KEY = "run/live_3d_pacing"  # QSettings: its pace, simulated seconds per real second (0: as fast as possible)


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def _section(title: str, layout: QVBoxLayout) -> None:
    if layout.count():
        layout.addSpacing(SPACE["md"])  # a section is further from the one before than its own rows are (LK-15)
    layout.addWidget(set_role(QLabel(title), role="section-title"))


class RunPage(QWidget):
    """The options of the mode shown. ``archive_changed`` carries the
    Monte Carlo archive folder typed or chosen."""

    archive_changed = Signal(str)
    pacing_changed = Signal(float)  # the live 3D View's pace, changed (also during a run)
    enable_monte_carlo = Signal()  # Enable Monte Carlo, from the note shown while it is off (audit G5)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        outer.addWidget(scroll)
        content = QWidget()
        content.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        scroll.setWidget(content)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        self.setProperty(INSET_INSIDE, True)  # it scrolls itself: the page inset is inside (UI audit UI-16)
        self.mode_label = set_role(QLabel(), tone="secondary")
        self.mode_label.setWordWrap(True)
        layout.addWidget(self.mode_label)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack)
        self.ground_link = GroundLinkSection()
        layout.addWidget(self.ground_link)
        self.ground_live = GroundLinkLive()
        layout.addWidget(self.ground_live)
        self.cfs = CfsSection()
        layout.addWidget(self.cfs)
        self.cfs_live = CfsLive()
        layout.addWidget(self.cfs_live)
        layout.addStretch(1)
        self.pages = {}
        self._build_single()
        self._build_monte_carlo()
        self._build_sil()
        self._build_sweep()
        self._build_solve()
        self._build_debug()
        self.sil_form = None
        self._sil_names: list[str] = []
        self._sil_key = ""  # the scenario's identity: the form's remembered choices are this scenario's
        self._sil_folder: Callable[[str], Path | None] = lambda _name: None
        self.show_mode("single")

    # -- the pages ----------------------------------------------------------------------------
    def _build_single(self) -> None:
        self._live_view_off = False
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        _section("While it runs", layout)
        self.live_plot_check = QCheckBox("Live plot: draw the plots as the run goes")
        self.live_plot_check.setToolTip("The plots follow the run; it takes a little longer.")
        layout.addWidget(self.live_plot_check)
        settings = _settings()
        self.live_view_check = QCheckBox("Show in 3D View while running")
        self.live_view_check.setToolTip("Results › 3D View opens and shows the run as it is computed: the "
                                        "spacecraft, its path and the Earth, with a LIVE badge. Also for Mission "
                                        "Sequences and long runs; not in SIL mode. Remembered.")
        self.live_view_check.setChecked(str(settings.value(_LIVE_VIEW_KEY, "false")).lower() == "true")
        layout.addWidget(self.live_view_check)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.pacing_label = QLabel("Pace")
        row.addWidget(self.pacing_label)
        self.pacing_combo = ComboBox()
        self.pacing_combo.setToolTip("How fast the run goes: as fast as the computer can, or held to a multiple "
                                     "of real time so it can be watched. Changes take effect at once, also "
                                     "during a run. Remembered.")
        for text, factor in PACING:
            self.pacing_combo.addItem(text, factor)
        try:
            saved = float(settings.value(_LIVE_PACING_KEY, 0.0))
        except (TypeError, ValueError):
            saved = 0.0
        self.pacing_combo.setCurrentIndex(max(0, self.pacing_combo.findData(saved)))
        self.pacing_label.setBuddy(self.pacing_combo)
        row.addWidget(self.pacing_combo)
        row.addStretch(1)
        layout.addLayout(row)
        self.live_view_check.toggled.connect(self._on_live_view)
        self.pacing_combo.currentIndexChanged.connect(self._on_pacing)
        self._on_live_view(self.live_view_check.isChecked(), save=False)
        self.stack.addWidget(page)
        self.pages["single"] = page

    def _on_live_view(self, on: bool, save: bool = True) -> None:
        self.pacing_label.setEnabled(on)
        set_off_reason(self.pacing_combo, on, "Off: the pace is for the 3D View during a run. Tick Show in 3D View "
                                              "while running to set it.")
        if save:
            _settings().setValue(_LIVE_VIEW_KEY, bool(on))

    def _on_pacing(self, _index: int) -> None:
        _settings().setValue(_LIVE_PACING_KEY, self.pacing())
        self.pacing_changed.emit(self.pacing())

    def live_view(self) -> bool:
        """Show in 3D View while running."""
        return self.live_view_check.isChecked() and not self._live_view_off

    def set_live_view_off(self, reason: str) -> None:
        """The next runs cannot be shown while they go: ``reason``. "": they can."""
        self._live_view_off = bool(reason)
        set_off_reason(self.live_view_check, not reason, reason)

    def pacing(self) -> float:
        """The pace: simulated seconds per real second (0: as fast as possible)."""
        return float(self.pacing_combo.currentData() or 0.0)

    def _build_monte_carlo(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        # Before the click, not after it: the mode is Monte Carlo but the
        # scenario's Monte Carlo is off (audit G5).
        self.monte_carlo_off = QWidget()
        off_row = QHBoxLayout(self.monte_carlo_off)
        off_row.setContentsMargins(0, 0, 0, 0)
        off_label = set_role(QLabel("Monte Carlo is off for this scenario, so Run has no batch to run."),
                             tone="secondary")
        off_label.setWordWrap(True)
        off_row.addWidget(off_label, 1)
        self.enable_monte_carlo_button = QPushButton("Enable Monte Carlo")
        self.enable_monte_carlo_button.setToolTip("Turns Monte Carlo on and opens Scenario › Monte Carlo, where its "
                                                  "runs and dispersions are set.")
        self.enable_monte_carlo_button.clicked.connect(self.enable_monte_carlo)
        off_row.addWidget(self.enable_monte_carlo_button)
        layout.addWidget(self.monte_carlo_off)
        _section("Archive folder", layout)
        note = set_role(QLabel("Every run of the batch is saved here; the Monte Carlo view of Results opens on it. "
                               "Remembered for this scenario. Its runs and dispersions are on Scenario › Monte "
                               "Carlo."), tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        row = QHBoxLayout()
        self.archive_edit = QLineEdit()
        self.archive_edit.setPlaceholderText("Empty: Run asks for a folder")
        self.archive_edit.editingFinished.connect(lambda: self.archive_changed.emit(self.archive_dir()))
        self.archive_browse = QPushButton("Browse...")
        self.archive_browse.clicked.connect(self._on_browse_archive)
        row.addWidget(self.archive_edit, 1)
        row.addWidget(self.archive_browse)
        layout.addLayout(row)
        # Flight software in the loop of every case (slice SW-24): the program of the SIL form.
        self.batch_sil_section = QWidget()
        sil_layout = QVBoxLayout(self.batch_sil_section)
        sil_layout.setContentsMargins(0, 0, 0, 0)
        _section("Flight software", sil_layout)
        self.batch_sil_check = QCheckBox("Fly every case with your flight software in the loop")
        self.batch_sil_check.setToolTip("Each case starts the program chosen in SIL mode. Its largest residual, "
                                        "dropped steps and requirement criteria become outcomes of the batch.")
        self.batch_sil_check.toggled.connect(lambda _checked: self._show_batch_sil())
        sil_layout.addWidget(self.batch_sil_check)
        self.batch_sil_label = set_role(QLabel(), tone="secondary")
        self.batch_sil_label.setWordWrap(True)
        sil_layout.addWidget(self.batch_sil_label)
        self.batch_sil_section.setVisible(False)  # until set_sil_spacecraft gives it names
        layout.addWidget(self.batch_sil_section)
        self.stack.addWidget(page)
        self.pages["monte_carlo"] = page

    def _show_batch_sil(self) -> None:
        """Which program the batch's cases would fly."""
        self.batch_sil_section.setVisible(bool(self._sil_names))
        self.batch_sil_label.setVisible(self.batch_sil_check.isChecked())
        program = self.sil_form.path_edit.text().strip() if self.sil_form is not None else ""
        self.batch_sil_label.setText(
            f"{self.sil_combo.currentText()} flies {Path(program).name if program else 'no program yet'}. Choose the "
            "program, and tick that you trust it, in SIL mode beside Run.")

    def batch_flight_software(self, archive_dir: Path):
        """(what every case of the batch flies, ""), None without the tick;
        or (None, why it cannot fly)."""
        if not self.batch_sil_check.isChecked() or not self._sil_names:
            return None, ""
        from ..sil.batch import for_batch
        from ..sil.contract import SilError

        name, options = self.sil_choice()
        if name is None:
            return None, options
        try:
            return for_batch(name, options, archive_dir), ""
        except SilError as exc:
            return None, str(exc)

    def _build_sil(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        _section("Flight software in the loop", layout)
        # The label and its list are one row, shown together: with no spacecraft to choose
        # there is no list and no label, only the note under it (UI audit UI-23).
        # A form row, so it shares the label column of the program's form under it (UI audit UI-26).
        self.sil_row = QWidget()
        row = QFormLayout(self.sil_row)
        row.setContentsMargins(0, 0, 0, 0)
        self.sil_label = QLabel("Spacecraft")
        self.sil_combo = ComboBox()
        self.sil_combo.setToolTip("The spacecraft whose exported flight software runs as a program in the loop")
        self.sil_combo.currentTextChanged.connect(self._build_sil_form)
        self.sil_label.setBuddy(self.sil_combo)
        row.addRow(self.sil_label, self.sil_combo)
        layout.addWidget(self.sil_row)
        self.sil_row.setVisible(False)  # until set_sil_spacecraft gives it names
        self.sil_none_label = set_role(QLabel("No spacecraft's flight software can be exported: Software › "
                                              "Projects says why."), tone="secondary")
        self.sil_none_label.setWordWrap(True)
        layout.addWidget(self.sil_none_label)
        self.sil_holder = QVBoxLayout()
        layout.addLayout(self.sil_holder)
        layout.addStretch(1)  # the lines at the top: room the stack gives the page goes under them
        self.stack.addWidget(page)
        self.pages["sil"] = page

    def _build_sweep(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        _section("Sweep folder", layout)
        note = set_role(QLabel("The sweep's points are kept here (sweep.json); Results › Sweep opens on it. Its "
                               "variables are on Scenario › Sweep."), tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        row = QHBoxLayout()
        self.sweep_edit = QLineEdit()
        self.sweep_edit.setPlaceholderText("Empty: Run asks for a folder")
        self.sweep_browse = QPushButton("Browse...")
        self.sweep_browse.clicked.connect(self._on_browse_sweep)
        row.addWidget(self.sweep_edit, 1)
        row.addWidget(self.sweep_browse)
        layout.addLayout(row)
        layout.addStretch(1)
        self.stack.addWidget(page)
        self.pages["sweep"] = page

    def _build_solve(self) -> None:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        _section("Solve", layout)
        note = set_role(QLabel("The variables and goals are on Scenario › Solve. Each try flies the whole "
                               "scenario; Results › Solve lists the runs and applies the values found."),
                        tone="secondary")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        self.stack.addWidget(page)
        self.pages["solve"] = page

    def sweep_dir(self) -> str:
        return self.sweep_edit.text().strip()

    def set_sweep_dir(self, folder: str) -> None:
        self.sweep_edit.setText(folder or "")

    def _on_browse_sweep(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Sweep folder", self.sweep_dir())
        if chosen:
            self.sweep_edit.setText(chosen)

    def _build_debug(self) -> None:
        from .inspect_panel import InspectPanel

        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        _section("Controls", layout)
        self.debug_controls = QHBoxLayout()
        self.debug_controls.setContentsMargins(0, 0, 0, 0)
        self.debug_buttons: dict[str, QToolButton] = {}
        layout.addLayout(self.debug_controls)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        self.run_to_label = QLabel("Run to")
        row.addWidget(self.run_to_label)
        self.run_to_combo = ComboBox()
        for text, kind in (("A mission time", "time"), ("The next event", "event"),
                           ("The next Mission Sequence command", "command")):
            self.run_to_combo.addItem(text, kind)
        self.run_to_combo.setToolTip("Where Run to stops the paused run.")
        self.run_to_label.setBuddy(self.run_to_combo)
        row.addWidget(self.run_to_combo)
        self.run_to_time = NumberField("s", 0.0, 1.0e10, decimals=3, step=60.0)
        self.run_to_time.setToolTip("The mission time: the run stops at the first task step at or after it.")
        row.addWidget(self.run_to_time)
        row.addStretch(1)
        layout.addLayout(row)
        self.run_to_combo.currentIndexChanged.connect(
            lambda _i: self.run_to_time.setVisible(self.run_to_combo.currentData() == "time"))
        _section("Inspect", layout)
        self.inspect_panel = InspectPanel()
        self.inspect_panel.setMinimumHeight(480)  # [px] the tables and the plot at a readable height
        layout.addWidget(self.inspect_panel, 1)
        self.stack.addWidget(page)
        self.pages["debug"] = page

    def set_debug_actions(self, actions: list) -> None:
        """The debug run's commands (Continue, Pause, Step, Run to), as
        buttons: the window owns them, their shortcuts and when they work."""
        for action in actions:
            button = QToolButton()
            set_role(button, variant="secondary")  # a command with its frame, as in an area's header (UI-11)
            button.setDefaultAction(action)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            self.debug_controls.addWidget(button)
            self.debug_buttons[action.data() or action.text()] = button
        self.debug_controls.addStretch(1)

    def run_to_choice(self) -> tuple[str, float]:
        """Run to's target: ``("time", t_s)``, ``("event", 0)`` or ``("command", 0)``."""
        kind = str(self.run_to_combo.currentData())
        return kind, (float(self.run_to_time.value()) if kind == "time" else 0.0)

    def set_monte_carlo_enabled(self, enabled: bool) -> None:
        """Show the "Monte Carlo is off" note with Enable while it is off."""
        self.monte_carlo_off.setVisible(not enabled)

    def show_mode(self, mode: str, label: str = "") -> None:
        """Show the options of ``mode``; ``label`` is its name as the top bar's mode button says it."""
        # The stack is as tall as the page shown, not its tallest page.
        for name, page in self.pages.items():
            policy = QSizePolicy.Policy.Preferred if name == mode else QSizePolicy.Policy.Ignored
            page.setSizePolicy(policy, policy)
        self.stack.setCurrentWidget(self.pages[mode])
        self.stack.adjustSize()
        self.ground_link.setVisible(mode in LINK_MODES)
        self.ground_link.refresh()
        self.cfs.setVisible(mode in CFS_MODES)
        self.cfs.refresh()
        doing = {
            "single": "Run builds the scenario in Basilisk and runs it once.",
            "monte_carlo": "Run runs the scenario's Monte Carlo batch.",
            "sil": "Run runs the scenario with a spacecraft's flight software as a program in the loop.",
            "sweep": "Run flies the scenario once per point of its sweep.",
            "solve": "Run finds the values of the scenario's solve that meet its goals.",
            "debug": "Run runs the scenario once, stopped at its start: continue, pause, step or run to a time, an "
                     "event or a command, and look at its messages and states at each stop. The results are the "
                     "same as a single run's.",
        }[mode]
        self.mode_label.setText(f"Mode: {label}, chosen beside Run in the top bar. {doing}" if label else doing)

    # -- Monte Carlo ----------------------------------------------------------------------------
    def archive_dir(self) -> str:
        return self.archive_edit.text().strip()

    def set_archive_dir(self, folder: str) -> None:
        self.archive_edit.setText(folder or "")

    def _on_browse_archive(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Monte Carlo archive directory", self.archive_dir())
        if chosen:
            self.archive_edit.setText(chosen)
            self.archive_changed.emit(chosen)

    # -- SIL ----------------------------------------------------------------------------------------
    def set_sil_spacecraft(self, names: list[str], folder_of: Callable[[str], Path | None],
                           scenario_key: str = "") -> None:
        """The spacecraft that can run SIL; ``folder_of(name)`` their export
        folder; ``scenario_key`` the scenario's identity, for the choices
        remembered from its last SIL run (SW-09)."""
        self._sil_folder = folder_of
        same_scenario = scenario_key == self._sil_key
        self._sil_key = scenario_key
        if names == self._sil_names and self.sil_form is not None and same_scenario:
            # The form stays (its choices with it); a new export folder is looked at (review FSW-UX-03).
            self.sil_form.set_export_folder(folder_of(self.sil_combo.currentText()))
            return
        self._sil_names = list(names)
        current = self.sil_combo.currentText()
        self.sil_combo.blockSignals(True)
        self.sil_combo.clear()
        self.sil_combo.addItems(names)
        if current in names:
            self.sil_combo.setCurrentText(current)
        self.sil_combo.blockSignals(False)
        self.sil_row.setVisible(bool(names))
        self.sil_none_label.setVisible(not names)
        self._build_sil_form(self.sil_combo.currentText())

    def _build_sil_form(self, name: str) -> None:
        from .sil_dialog import SilRunDialog

        if self.sil_form is not None:
            self.sil_form.setParent(None)
            self.sil_form.deleteLater()
            self.sil_form = None
        if not name:
            return
        form = SilRunDialog(name, self._sil_folder(name), self, scenario_key=self._sil_key,
                            others={other: self._sil_folder(other) for other in self._sil_names if other != name})
        embed_dialog(form)
        form.layout().setContentsMargins(0, 0, 0, 0)
        self.sil_holder.addWidget(form)
        self.sil_form = form
        self._show_batch_sil()
        finish_form(self.pages["sil"])  # the spacecraft and the program's form on one label column, fields at width

    def pick_sil_program(self, spacecraft: str, program: str) -> bool:
        """The SIL form with ``program`` for ``spacecraft``; its consent stays with the user."""
        if spacecraft not in self._sil_names:
            return False
        self.sil_combo.setCurrentText(spacecraft)
        self.sil_form.path_edit.setText(program)
        return True

    def showEvent(self, event):  # noqa: N802 -- Qt API name
        """Shown: the SIL form looks for a new build or a rebuild (review
        FSW-UX-03: a build made while another page was shown)."""
        super().showEvent(event)
        if self.sil_form is not None:
            self.sil_form.refresh_program()
            self._show_batch_sil()

    def sil_programs(self) -> dict[str, str]:
        """The programs of the SIL form that may run: ``{spacecraft: path}``; none until each has its tick."""
        if self.sil_form is None or not self.sil_form.run_button.isEnabled():
            return {}
        options = self.sil_form.to_options()
        return {self.sil_combo.currentText(): options.binary} | {other.name: other.binary for other in options.others}

    def sil_choice(self):
        """(spacecraft, options) for Run, or (None, why not): one reason
        per case, from the form, which hashes the program again first
        (review FSW-UX-01, -04)."""
        name = self.sil_combo.currentText()
        if not name or self.sil_form is None:
            return None, "SIL needs a spacecraft whose flight software can be exported: see Flight Software"
        why = self.sil_form.refusal()
        if why or not self.sil_form.run_button.isEnabled():
            return None, why or "The program cannot be run yet: see the form under Spacecraft."
        self.sil_form.remember()  # the next SIL run of this spacecraft starts from these choices (SW-09)
        return name, self.sil_form.to_options()
