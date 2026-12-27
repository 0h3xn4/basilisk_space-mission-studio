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
"""The Software area (FSW review SW-10, FSW-UX-06): the flight software
features in one place, with the side list of :mod:`gui.workspace_area`
(the Thermal area's design).

* **Projects**: each spacecraft's flight software export
  (:class:`.fsw_workbench_widget.FlightSoftwareWidget`); was Exports ›
  Flight Software.
* **SIL runs**: the SIL runs of this session, newest first, and the
  comparison of the one picked (:class:`.sil_comparison_widget.SilComparisonWidget`).
  A SIL run still starts from Run in SIL mode (one Run, ux-audit U-18):
  **Prepare a SIL run** opens it.

* **Firmware**: the scenario's firmware projects, built and tested
  (:class:`.firmware_page.FirmwarePage`, slice FIL-09; decision FIL-6
  as review SW-10 changed it).
* **SIL criteria**: what each spacecraft's SIL runs are judged on and the
  faults they run with (:class:`.firmware_editor.SilEditor`, decision FE-5).
* **Modules and modes**: each spacecraft's own flight software modules and
  pointing modes (:class:`.flight_software_editor.FlightSoftwareEditor`,
  slice SW-22).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .data_table import DataTable, Row
from .theme import ROW_HEIGHT, set_role
from .workspace_area import Workspace

PROJECTS_PAGE = "Projects"
FIRMWARE_PAGE = "Firmware"
SIL_RUNS_PAGE = "SIL runs"
SIL_CRITERIA_PAGE = "SIL criteria"
MODULES_PAGE = "Modules and modes"
_HEADERS = ("Finished (UTC)", "Spacecraft", "Outcome", "Steps", "Dropped steps")
_NUMERIC = (3, 4)
_LISTED_ROWS = 6  # the run list's height in rows before it scrolls
_MARKS = {
    "Completed": ("circle-check", "status.normal", "status.normal.text"),
    "Stopped": ("circle-x", "status.critical", "status.critical.text"),
    "Not started": ("circle-x", "status.critical", "status.critical.text"),
    "Ended": ("circle-minus", "text.secondary", "text.secondary"),
}


@dataclass
class SilRun:
    """One SIL run of this session as the comparison shows it: its report
    and how it ended (``failure``), or why it did not start (``refusal``)."""

    spacecraft: str
    report: object = None  # sil.report.SilReport, None for a refusal
    failure: str = ""
    origin: str = ""
    message_types: dict = field(default_factory=dict)
    refusal: str | None = None
    finished_utc: str = field(default_factory=lambda: datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))

    @property
    def outcome(self) -> str:
        if self.refusal is not None:
            return "Not started"
        if self.failure:
            return "Stopped"
        return "Completed" if self.report is not None and self.report.completed else "Ended"

    def row(self) -> Row:
        outcome = self.outcome
        reason = self.refusal if self.refusal is not None else self.failure
        report = self.report
        return Row([self.finished_utc, self.spacecraft, outcome,
                    str(report.steps) if report is not None else "",
                    str(report.dropped_steps) if report is not None else ""],
                   tooltips={2: reason} if reason else {}, marks={2: _MARKS[outcome]})


class SilRunsPage(QWidget):
    """This session's SIL runs over the comparison of the one picked. The
    newest run is listed and shown as it ends; picking an earlier one shows
    its comparison again."""

    setup_requested = Signal()  # Prepare a SIL run: Run › Run in SIL mode

    def __init__(self, comparison: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.comparison = comparison
        self.runs: list[SilRun] = []  # newest first
        self._listing = False  # listing a new run: the comparison shows it already
        layout = QVBoxLayout(self)
        commands = QHBoxLayout()
        intro = QLabel("The SIL runs of this session, newest first. Pick one to see its comparison. A SIL run starts "
                       "from Run in SIL mode.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        commands.addWidget(intro, 1)
        self.setup_button = QPushButton("Prepare a SIL run")
        self.setup_button.setToolTip("Choose SIL beside Run and open Run › Run, where its program is picked.")
        self.setup_button.clicked.connect(self.setup_requested)
        commands.addWidget(self.setup_button)
        layout.addLayout(commands)
        self.table = DataTable("No SIL run in this session yet.")
        self.table.set_single_pick()
        self.table.row_chosen.connect(self._on_chosen)
        self.table.setMaximumHeight(ROW_HEIGHT * (_LISTED_ROWS + 2))
        layout.addWidget(self.table)
        # While a SIL run goes: its steps, largest residual and plots (review FSW-UX-15, slice SW-15).
        from .sil_live import SilLivePanel

        self.live_panel = SilLivePanel()
        layout.addWidget(self.live_panel, 1)
        layout.addWidget(comparison, 1)
        # Takes the room only while the live panel and the comparison are hidden: the list stays at the top
        # (it sat 96 px down, in the middle of the page's height, before the first SIL run; WK-14).
        layout.addStretch(0)
        # Until the first SIL run the table's empty state says it all: the
        # comparison's own "No SIL run yet" said it twice (visual sweep VS-08).
        comparison.setVisible(False)
        self.table.set_table(_HEADERS, [], numeric=_NUMERIC)

    def run_started(self, spacecraft: str) -> None:
        """A SIL run starts: the live panel shows it over the comparison."""
        self.live_panel.start(spacecraft)
        self.comparison.setVisible(False)

    def run_ended(self) -> None:
        """The SIL run ended without a report (it did not start): the comparison is back."""
        if self.live_panel.isVisibleTo(self):
            self.live_panel.stop()
            self.comparison.setVisible(bool(self.runs))

    def add_run(self, run: SilRun) -> None:
        """A SIL run that ended or was refused (the comparison shows it already)."""
        self.live_panel.stop()
        self.runs.insert(0, run)
        self.comparison.setVisible(True)
        self._listing = True
        try:
            self.table.set_table(_HEADERS, [entry.row() for entry in self.runs], numeric=_NUMERIC)
            self.table.view.selectRow(0)
        finally:
            self._listing = False

    def shown_run(self) -> SilRun | None:
        row = self.table.chosen_row()
        return self.runs[row] if row is not None and row < len(self.runs) else None

    def _on_chosen(self, row: int) -> None:
        if self._listing or not 0 <= row < len(self.runs):
            return
        run = self.runs[row]
        if run.refusal is not None:
            self.comparison.show_refusal(run.spacecraft, run.refusal)
        else:
            self.comparison.show_report(run.report, run.failure, origin=run.origin, message_types=run.message_types)


class SoftwareWorkspace(Workspace):
    """The Software area's pages: Projects, Firmware, SIL runs, SIL criteria and Modules and modes (Control
    margins are in the Attitude area, decision AW-6)."""

    def __init__(self, flight_software_widget, parent: QWidget | None = None) -> None:
        super().__init__("Software", parent)
        self.flight_software_widget = flight_software_widget
        self.sil_runs_page = SilRunsPage(flight_software_widget.comparison)
        flight_software_widget.sil_result.connect(self.sil_runs_page.add_run)
        self.projects_item = self.add_page(PROJECTS_PAGE, flight_software_widget)
        from .firmware_page import FirmwarePage

        self.firmware_page = FirmwarePage()
        self.firmware_item = self.add_page(FIRMWARE_PAGE, self.firmware_page)
        self.sil_runs_item = self.add_page(SIL_RUNS_PAGE, self.sil_runs_page)
        from .firmware_editor import SilEditor

        self.sil_criteria_page = SilEditor()  # what the SIL runs are judged on (decision FE-5)
        self.sil_criteria_item = self.add_page(SIL_CRITERIA_PAGE, self.sil_criteria_page)
        from .flight_software_editor import FlightSoftwareEditor

        self.modules_page = FlightSoftwareEditor()
        self.modules_item = self.add_page(MODULES_PAGE, self.modules_page)
