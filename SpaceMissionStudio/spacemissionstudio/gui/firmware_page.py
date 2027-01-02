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
"""Software › Firmware (slice FIL-09, decisions FT-1 to FT-9): the
scenario's firmware projects, built and tested from the page (design
section 5.3; decision FIL-6 as changed by review SW-10).

* The **project list** (left): each project of the scenario's
  ``firmware`` section with its interface, spacecraft, devices and a
  status badge with its word (**Not built**, **Built**, **Build failed**,
  **Source changed**, **Passed**, **Failed**).
* The **project page** (right), in tabs:

  - **Source**: the folder, the interface, the rate, the entry functions
    and the flags, and the files the build takes with their SHA-256
    (hashed in a worker);
  - **Build** (``Ctrl+B`` on the page): the compiler and flags of the
    last build, its findings in a ``NoteList``, and its commands folded;
  - **Tests** (**Run Tests**, ``Ctrl+Shift+B`` on the page): the cases,
    the project's own or the interface's standard ones, filled as each
    case ends;
  - **Report**: the summary, the verdicts, the plots of the case picked,
    **Export Evidence...** and **Open Report...** (a saved
    ``fil_report.json``).

Builds and tests run in workers (``QThread``, never a GUI wait) with
**Cancel**. The attitude flight software builds here too (slice FIL-08);
its closed-loop cases come with slice FIL-19, so its Tests tab says to
fly it with Run in SIL mode.
"""

from __future__ import annotations

from pathlib import Path, PurePosixPath

from PySide6.QtCore import QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QPushButton, QSplitter, QTabWidget, QVBoxLayout,
                               QWidget)

from .background_threads import start_detached
from .badges import ACCENT, DANGER, MUTED, SUCCESS, WARNING, set_badge
from .build_commands_dialog import may_build
from .data_table import DataTable, Row
from .run_worker import failure_text
from .theme import SPACE, set_role
from .value_sheet import FoldSection, NoteList, ValueSheet
from .widgets import set_off_reason

SOURCE_TAB, SETUP_TAB, BUILD_TAB, TESTS_TAB, REPORT_TAB = "Source", "Setup", "Build", "Tests", "Report"
_PROJECT_HEADERS = ("Project", "Interface", "Spacecraft", "Devices", "Status")
_FILE_HEADERS = ("File", "Size [B]", "SHA-256")
_CASE_HEADERS = ("Case", "Title", "Kind", "Duration [s]", "Criteria", "Verdict")
_VERDICT_HEADERS = ("Case", "Metric", "Signal", "Value", "Comparator", "Limit", "Unit", "Verdict")
_BADGES = {
    "Not built": MUTED, "Built": SUCCESS, "Build failed": DANGER, "Source changed": WARNING, "Passed": SUCCESS,
    "Failed": DANGER, "Building...": ACCENT, "Testing...": ACCENT,
}
_MARKS = {
    "passed": ("circle-check", "status.normal", "status.normal.text"),
    "failed": ("circle-x", "status.critical", "status.critical.text"),
    "error": ("circle-x", "status.critical", "status.critical.text"),
    "no_value": ("circle-minus", "text.secondary", "text.secondary"),
}
_EMPTY = ("No firmware project in this scenario. New Firmware Test... names your C folder and what it serves: a "
          "wheel, the torque rods, the thrusters' valves, or the attitude flight software.")
_ATTITUDE_TESTS = ("Attitude › Controller test flies a turn with this program, next to other controllers. To fly the "
                   "whole mission, build it here and click Fly in SIL Mode...")


def project_rows(projects, statuses: dict[str, str]) -> list[Row]:
    """The project list's rows, each status with its mark."""
    rows = []
    for project in projects:
        status = statuses.get(project.id, "Not built")
        interface = f"{project.interface.kind.replace('_', ' ').capitalize()}, version {project.interface.version}"
        if project.is_attitude():
            interface = "Control law in C" if project.is_control_law() else "Attitude flight software"
        devices = ", ".join(project.devices) or ("the spacecraft" if project.is_attitude() else
                                                 f"all {project.group().unit}s" if project.group() else "each wheel")
        mark = {"Built": "passed", "Passed": "passed", "Build failed": "failed", "Failed": "failed"}.get(status)
        rows.append(Row((project.name, interface, project.spacecraft, devices, status), notes={0: project.id},
                        marks={4: _MARKS[mark]} if mark else {}))
    return rows


def latest_build(project, scenario_path) -> dict | None:
    """The record of the project's newest build in its builds folder, or None."""
    from ..fil.build import read_record
    from ..fil.project import builds_root

    root = builds_root(project, scenario_path)
    try:
        records = [r for r in (read_record(p.parent) for p in root.glob("*/build.json")) if r is not None]
    except OSError:
        return None
    return max(records, key=lambda r: str(r.get("built_utc", "")), default=None)


def source_files(folder: Path, source) -> list[tuple[str, int, str]]:
    """The files the build snapshots and the patterns select (``.c`` and
    ``.h``), with their size and SHA-256 (design section 11.1, step 1)."""
    from ..fil.build import MAX_FILES, left_out
    from ..hashing import file_sha256

    root = folder.resolve()
    found = []
    for path in sorted(root.rglob("*")):
        relative = PurePosixPath(path.relative_to(root).as_posix())
        if left_out(Path(relative)) or not path.is_file() or path.suffix not in (".c", ".h"):
            continue
        if any(relative.full_match(p) for p in source.include) and not any(relative.full_match(p)
                                                                           for p in source.exclude):
            found.append((relative.as_posix(), path.stat().st_size, file_sha256(path)))
            if len(found) >= MAX_FILES:
                break
    return found


def report_verdict_rows(report: dict) -> list[Row]:
    """The verdicts table of a report (``fil_report.json``)."""
    rows = []
    for v in report["verdicts"]:
        value = "-" if v["value"] is None else f"{v['value']:.6g}"
        verdict = str(v["verdict"]).lower()
        rows.append(Row((v["case"], v["metric"], v["signal"], value, v["comparator"], f"{v['limit']:.6g}", v["unit"],
                         verdict.replace("_", " ")), marks={7: _MARKS.get(verdict, _MARKS["no_value"])}))
    return rows


def report_summary_rows(report: dict) -> list[tuple[str, str, str]]:
    summary = report["summary"]
    counts = summary["counts"]
    return [("Project", f"{summary['project_name']} ({summary['project_id']})", ""),
            ("Interface", summary["interface"]["title"], ""),
            ("Device", f"{summary['spacecraft']} / {summary['device']}", ""),
            ("Rate", f"{summary['rate_hz']:g}", "Hz"),
            ("Program SHA-256", summary["program_sha256"] or "-", ""),
            ("Build key", summary["build_key"] or "-", ""),
            ("Cases", f"{counts['passed']} passed, {counts['failed']} failed, {counts['error']} with errors", "")]


class _Job(QThread):
    """A build, or a build then the tests, of one project (design
    section 11.1). ``tests``: run the cases after the build."""

    progress = Signal(str)
    built = Signal(object)  # fil.build.BuildResult (also of a build that failed)
    case_done = Signal(object)  # fil.cases.CaseResult, as each case ends
    tested = Signal(object)  # the list of CaseResult
    failed = Signal(str)  # could not start: no compiler, a refused project, no Basilisk
    cancelled = Signal()

    def __init__(self, scenario, project, scenario_path, tests: bool) -> None:
        """The user has agreed to the project's own build commands, if it has any (slice SW-20)."""
        super().__init__()  # no parent (K-44): start_detached keeps it
        self.scenario, self.project, self.scenario_path, self.tests = scenario, project, scenario_path, tests
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        from ..fil.build import BuildError
        from ..fil.compilers import Cancelled
        from ..fil.flags import FlagError
        from ..fil.project import ProjectError

        try:
            self._run()
        except Cancelled:
            self.cancelled.emit()
        except (BuildError, FlagError, ProjectError) as exc:
            self.failed.emit(str(exc))
        except (Exception, SystemExit) as exc:  # noqa: BLE001 -- every failure is shown, named
            self.failed.emit(failure_text(exc))

    def _run(self) -> None:
        from ..fil.compilers import find_compilers

        finding = find_compilers(progress=self.progress.emit, cancelled=lambda: self._cancel)
        if finding.selected is None:
            self.failed.emit(f"{finding.summary} See Settings › Firmware.")
            return
        say = lambda text, _fraction: self.progress.emit(text)  # noqa: E731 -- one line
        if self.project.is_attitude():
            from ..fil.attitude import build_attitude

            result = build_attitude(self.scenario, self.project, self.scenario_path, finding.selected, progress=say,
                                    cancelled=lambda: self._cancel, run_commands=True)
            self.built.emit(result)
            return
        from ..fil.frames import project_interface
        from ..fil.interfaces import get
        from ..fil.project import build_project, run_project, target

        where = target(self.scenario, self.project)
        interface = project_interface(self.project, get(self.project.interface.kind, self.project.interface.version))
        result = build_project(where, self.scenario_path, interface, finding.selected, progress=say,
                               cancelled=lambda: self._cancel, run_commands=True)
        self.built.emit(result)
        if self.tests and result.succeeded and not self._cancel:
            programs = self._wheel_programs(where, interface, result, finding.selected, say)
            if programs is False:
                return
            self.progress.emit("Running the cases")
            folder = str(Path(self.scenario_path).resolve().parent) if self.scenario_path else None
            results = run_project(where, result.programs["fil_host"], interface, on_case=self.case_done.emit,
                                  cancelled=lambda: self._cancel, scenario=self.scenario, programs=programs,
                                  model_base_dir=folder)
            self.tested.emit(results)

    def _wheel_programs(self, where, interface, result, compiler, say):
        """{wheel: program} when a case flies the scenario (slice FIL-19): a
        build for each wheel the project runs on; None when no case does;
        False when a build failed (it is shown)."""
        from ..fil.project import build_project, device_targets, needs_closed_loop

        if not needs_closed_loop(where, interface):
            return None
        programs = {where.device: result.programs["fil_host"]}
        for other in device_targets(self.scenario, self.project):
            if other.device in programs or self._cancel:
                continue
            built = build_project(other, self.scenario_path, interface, compiler, progress=say,
                                  cancelled=lambda: self._cancel, run_commands=True)
            if not built.succeeded:
                self.built.emit(built)
                return False
            programs[other.device] = built.programs["fil_host"]
        return programs


class _SourceScan(QThread):
    """Lists and hashes the project's source files (never on the GUI thread)."""

    scanned = Signal(str, object)  # project id, list of (path, size, sha256) or the reason as text

    def __init__(self, project, folder: Path) -> None:
        super().__init__()
        self.project, self.folder = project, folder

    def run(self) -> None:
        try:
            self.scanned.emit(self.project.id, source_files(self.folder, self.project.source))
        except OSError as exc:
            self.scanned.emit(self.project.id, f"cannot read {self.folder}: {exc}")


class FirmwarePage(QWidget):
    """Software › Firmware (module docstring). ``new_requested``: New
    Firmware Test... (the window opens the wizard, slice FIL-10).
    ``fly_requested``: Fly in SIL Mode, the spacecraft and its program.
    ``section_changed``: Setup's Apply, the firmware section with the
    project as edited (the window gives it to the Scenario editor)."""

    new_requested = Signal()
    fly_requested = Signal(str, str)
    section_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scenario = None
        self._path: Path | None = None  # the scenario file (the source folder and the builds folder hang on it)
        self._path_provider = None  # gives the scenario file at each refresh (the window's), else set_scenario's
        self._project = None
        self._job: _Job | None = None
        self._job_project: str | None = None
        self._scans: list[_SourceScan] = []
        self._statuses: dict[str, str] = {}
        self._builds: dict[str, object] = {}  # project id -> its last BuildResult (this session)
        self._results: dict[str, list] = {}  # project id -> its last CaseResults (this session)
        self._reports: dict[str, dict] = {}  # project id -> its last report
        self._live: list = []  # the cases ended so far in the run going on
        self._files: dict[str, list] = {}
        self.shown_report: dict | None = None
        layout = QVBoxLayout(self)
        intro = QLabel("Your C firmware, built and tested against the scenario's devices. The code runs on this "
                       "computer with your rights: build only code that you trust.")
        intro.setWordWrap(True)
        set_role(intro, tone="secondary")
        top = QHBoxLayout()
        top.addWidget(intro, 1)
        self.new_button = QPushButton("New Firmware Test...")
        self.new_button.setToolTip("Add a firmware project: what it tests, your folder, its entry functions.")
        self.new_button.clicked.connect(self.new_requested)
        top.addWidget(self.new_button)
        layout.addLayout(top)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.projects = DataTable(_EMPTY, action="New Firmware Test...")
        self.projects.action_requested.connect(self.new_requested)
        self.projects.set_single_pick()
        self.projects.row_chosen.connect(self._on_project_chosen)
        splitter.addWidget(self.projects)
        splitter.addWidget(self._project_page())
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)
        self._add_shortcuts()
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(300)  # [ms] every keystroke re-validates: look once typing pauses
        self._refresh_timer.timeout.connect(self.refresh)
        self._show_project(None)

    # ------------------------------------------------------------------ layout

    def _project_page(self) -> QWidget:
        page = QWidget()
        column = QVBoxLayout(page)
        column.setContentsMargins(SPACE["md"], 0, 0, 0)
        header = QHBoxLayout()
        self.title = set_role(QLabel(""), role="heading")
        self.badge = QLabel()
        header.addWidget(self.title, 1)
        header.addWidget(self.badge)
        column.addLayout(header)
        self.job_line = set_role(QLabel(""), tone="secondary")
        self.job_line.setWordWrap(True)
        self.job_line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(self.job_line)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._source_tab(), SOURCE_TAB)
        from .firmware_editor import ProjectEditor

        self.setup = ProjectEditor()  # the build settings, bus, plant and own cases (decision FE-1)
        self.setup.section_changed.connect(self.section_changed)
        self.tabs.addTab(self.setup, SETUP_TAB)
        self.tabs.addTab(self._build_tab(), BUILD_TAB)
        self.tabs.addTab(self._tests_tab(), TESTS_TAB)
        self.report_page = self._report_tab()
        self.tabs.addTab(self.report_page, REPORT_TAB)
        column.addWidget(self.tabs, 1)
        return page

    def _source_tab(self) -> QWidget:
        tab = QWidget()
        column = QVBoxLayout(tab)
        self.source_sheet = ValueSheet("Project")
        column.addWidget(self.source_sheet)
        from .firmware_starter import StarterRow

        self.starter = StarterRow()  # for a project whose files are not there yet (decision CFT-3)
        self.starter.written.connect(self.refresh)
        column.addWidget(self.starter)
        self.files = DataTable("No C file in the folder matches the project's patterns.")
        column.addWidget(self.files, 1)
        return tab

    def _build_tab(self) -> QWidget:
        tab = QWidget()
        column = QVBoxLayout(tab)
        buttons = QHBoxLayout()
        self.build_status = set_role(QLabel("Not built yet."), tone="secondary")
        self.build_status.setWordWrap(True)
        buttons.addWidget(self.build_status, 1)
        self.build_button = QPushButton("Build")
        self.build_button.setToolTip("Build the project with the compiler of Settings › Firmware (Ctrl+B). Press "
                                     "again to cancel.")
        self.build_button.clicked.connect(lambda: self.start(tests=False))
        buttons.addWidget(self.build_button)
        self.fly_button = QPushButton("Fly in SIL Mode...")
        self.fly_button.setToolTip("Put this program into Run › Run, to fly the whole mission with it")
        self.fly_button.clicked.connect(self._on_fly)
        self.fly_button.hide()
        buttons.addWidget(self.fly_button)
        column.addLayout(buttons)
        self.build_sheet = ValueSheet("Compiler and flags", empty="Build the project to see its compiler and flags.")
        column.addWidget(self.build_sheet)
        self.findings = NoteList("finding", empty="No findings.")
        column.addWidget(self.findings)
        self.commands_label = set_role(QLabel(""), role="mono")
        self.commands_label.setWordWrap(True)
        self.commands_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.commands_fold = FoldSection("Compiler commands", self.commands_label)
        column.addWidget(self.commands_fold)
        column.addStretch(1)
        return tab

    def _tests_tab(self) -> QWidget:
        tab = QWidget()
        column = QVBoxLayout(tab)
        buttons = QHBoxLayout()
        self.tests_note = set_role(QLabel(""), tone="secondary")
        self.tests_note.setWordWrap(True)
        buttons.addWidget(self.tests_note, 1)
        self.run_button = QPushButton("Run Tests")
        self.run_button.setToolTip("Build the project if its files changed, then run each case on the bench "
                                   "(Ctrl+Shift+B). Press again to stop after the case that runs.")
        self.run_button.clicked.connect(lambda: self.start(tests=True))
        buttons.addWidget(self.run_button)
        column.addLayout(buttons)
        self.cases = DataTable("The project has no cases.")
        column.addWidget(self.cases, 1)
        return tab

    def _report_tab(self) -> QWidget:
        from .svg_plot import SvgPlotView

        tab = QWidget()
        column = QVBoxLayout(tab)
        buttons = QHBoxLayout()
        self.report_note = set_role(QLabel("Run the tests to see their report."), tone="secondary")
        self.report_note.setWordWrap(True)
        buttons.addWidget(self.report_note, 1)
        self.open_button = QPushButton("Open Report...")
        self.open_button.setToolTip("Show a saved fil_report.json (written by Export Evidence... or fil test --out).")
        self.open_button.clicked.connect(self._on_open_report)
        buttons.addWidget(self.open_button)
        self.export_button = QPushButton("Export Evidence...")
        self.export_button.setToolTip("Write the report, its HTML page, a CSV file per case, the build record, the "
                                      "interface and the scenario as run into a folder.")
        self.export_button.clicked.connect(self._on_export)
        buttons.addWidget(self.export_button)
        column.addLayout(buttons)
        self.summary = ValueSheet("Summary")
        column.addWidget(self.summary)
        self.verdicts = DataTable("No verdicts yet.")
        self.verdicts.set_single_pick()
        self.verdicts.row_chosen.connect(self._on_verdict_chosen)
        column.addWidget(self.verdicts, 1)
        self.plot = SvgPlotView("The case's plot", "Pick a verdict to see its case's plots.")
        column.addWidget(self.plot, 1)
        return tab

    def _add_shortcuts(self) -> None:
        """Ctrl+B and Ctrl+Shift+B on the page (decision FT-4: Ctrl+Shift+T is the pointing budget's)."""
        for keys, tests in (("Ctrl+B", False), ("Ctrl+Shift+B", True)):
            action = QAction(self)
            action.setShortcut(QKeySequence(keys))
            action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            action.triggered.connect(lambda _checked=False, t=tests: self.start(tests=t))
            self.addAction(action)

    # ------------------------------------------------------------------ inputs

    def set_scenario(self, scenario, path: str | Path | None) -> None:
        """The scenario and its file (None until it is saved); the page
        follows once the edits pause."""
        self._scenario = scenario
        self._path = Path(path) if path else None
        self._refresh_timer.start()

    def set_path_provider(self, provider) -> None:
        """``provider()`` gives the scenario file (or None) when the page
        looks: a file opened or saved after the scenario was set counts."""
        self._path_provider = provider

    def refresh_if_shown(self) -> None:
        if self.isVisible():
            self.refresh()

    def refresh(self) -> None:
        """The project list and the project shown, from the scenario now."""
        self._refresh_timer.stop()
        if self._path_provider is not None:
            found = self._path_provider()
            self._path = Path(found) if found else None
        projects = self._project_list()
        for project in projects:
            if project.id not in self._statuses:
                record = latest_build(project, self._path)
                self._statuses[project.id] = ("Not built" if record is None
                                              else "Built" if record.get("succeeded") else "Build failed")
        self.projects.set_table(_PROJECT_HEADERS, project_rows(projects, self._statuses))
        ids = [p.id for p in projects]
        keep = self._project.id if self._project is not None and self._project.id in ids else None
        if keep is not None:
            self.projects.view.selectRow(ids.index(keep))
            self._show_project(projects[ids.index(keep)])
        elif projects:
            self.projects.view.selectRow(0)
            self._show_project(projects[0])
        else:
            self._show_project(None)

    def _project_list(self) -> list:
        firmware = getattr(self._scenario, "firmware", None)
        return list(firmware.projects) if firmware is not None else []

    def project(self):
        """The project shown, or None."""
        return self._project

    def show_project_id(self, project_id: str) -> None:
        """Pick and show the project ``project_id`` (a new one, after the wizard)."""
        self.refresh()
        ids = [p.id for p in self._project_list()]
        if project_id in ids:
            self.projects.view.selectRow(ids.index(project_id))
            self._show_project(self._project_list()[ids.index(project_id)])

    def status(self, project_id: str) -> str:
        return self._statuses.get(project_id, "Not built")

    def _on_project_chosen(self, row: int) -> None:
        projects = self._project_list()
        if 0 <= row < len(projects):
            self._show_project(projects[row])

    # ------------------------------------------------------------------ display

    def _show_project(self, project) -> None:
        self._project = project
        shown = project is not None
        self.tabs.setEnabled(shown)
        self.title.setText(project.name if shown else "No project")
        self._set_badge()
        self.setup.set_project(project, self._scenario)
        if not shown:
            self.job_line.setText("")
            return
        self._show_source(project)
        self._show_build(self._builds.get(project.id), latest_build(project, self._path))
        self._show_cases(project)
        report = self._reports.get(project.id)
        if report is not None:
            self.show_report(report, self._results.get(project.id))
        else:
            self._clear_report()
        self._update_buttons()

    def _set_badge(self) -> None:
        project = self._project
        status = ("Building..." if self._job_project == getattr(project, "id", None) and self._job is not None
                  else self.status(project.id) if project is not None else "")
        self.badge.setText(status)
        self.badge.setVisible(bool(status))
        if status:
            set_badge(self.badge, _BADGES.get(status, MUTED))

    def _folder(self, project) -> Path | None:
        """The project's source folder, or None while a relative folder has
        no saved scenario to hang on."""
        from ..schema.firmware import source_folder

        if not Path(project.source.folder).is_absolute() and self._path is None:
            return None
        return source_folder(project, self._path)

    def _show_source(self, project) -> None:
        source = project.source
        entry = source.entry
        rate = "-" if project.is_attitude() else f"{project.rate():g}"
        folder = self._folder(project)
        self.source_sheet.set_rows([
            ("Folder", str(folder) if folder is not None else f"{source.folder} (save the scenario first)", ""),
            ("Interface", f"{project.interface.kind}, version {project.interface.version}", ""),
            ("Spacecraft", project.spacecraft, ""),
            ("Rate", rate, "" if project.is_attitude() else "Hz"),
            ("Entry functions", ", ".join(n for n in (entry.init, entry.reset, entry.step) if n) or "the defaults",
             ""),
            ("C standard", source.c_standard, ""), ("Warnings", source.warnings, ""),
            ("Patterns", ", ".join(source.include) + (f"; not {', '.join(source.exclude)}" if source.exclude else ""),
             "")])
        self.starter.set_project(self._scenario, project, folder)
        known = self._files.get(project.id)
        self._fill_files(known if known is not None else [])
        if folder is not None and folder.is_dir():
            scan = _SourceScan(project, folder)
            scan.scanned.connect(self._on_scanned)
            self._scans = [s for s in self._scans if s.isRunning()] + [scan]
            start_detached(scan)
        else:
            self.files.empty_label.setText("The source folder is not there yet: save the scenario, then press Create Starter "
                                           "Files." if folder is None else
                                           "The source folder is not there yet. Create Starter Files makes it, or choose "
                                           "another folder in Setup.")
            self._fill_files([])

    def _fill_files(self, files) -> None:
        rows = [Row((path, str(size), digest), keys=(path, size, digest)) for path, size, digest in files]
        self.files.set_table(_FILE_HEADERS, rows, numeric=(1,))

    def _on_scanned(self, project_id: str, found) -> None:
        if isinstance(found, str):
            if self._project is not None and self._project.id == project_id:
                self.files.empty_label.setText(found)
                self._fill_files([])
            return
        self._files[project_id] = found
        if self._project is not None and self._project.id == project_id:
            self._fill_files(found)
            self._check_changed(project_id, found)

    def _check_changed(self, project_id: str, found) -> None:
        """**Source changed** when the files differ from the last build's."""
        from ..fil.project import user_sources

        if self.status(project_id) not in ("Built", "Passed", "Failed") or self._project is None:
            return
        record = latest_build(self._project, self._path)
        if record is None:
            return
        built = user_sources(record)
        now = {path: digest for path, _size, digest in found}
        if any(built.get(path) != digest for path, digest in now.items() if path.endswith((".c", ".h"))):
            self._set_status(project_id, "Source changed")

    def _show_build(self, result, record: dict | None) -> None:
        from ..fil.diagnostics import build_summary, note_text

        record = result.record if result is not None else record
        if record is None:
            self.build_status.setText("Not built yet.")
            self.build_sheet.set_rows([])
            self.findings.set_notes([])
            self.commands_label.setText("")
            return
        compiler, options = record.get("compiler", {}), record.get("options", {})
        self.build_sheet.set_rows([
            ("Compiler", f"{compiler.get('name', '')} {compiler.get('version', '')}".strip(), ""),
            ("Target", str(compiler.get("target", "")), ""),
            ("C standard", str(options.get("standard", "")), ""), ("Warnings", str(options.get("warnings", "")), ""),
            ("Built by", "its own commands" if "own_build" in record else "the app", ""),
            ("Build key", str(record.get("build_key", "")), ""), ("Built (UTC)", str(record.get("built_utc", "")), "")])
        if result is not None:
            self.build_status.setText(build_summary(result))
            self.findings.set_notes([note_text(f) for f in result.findings if f.severity != "note"])
        else:
            self.build_status.setText("Last build: " + ("succeeded" if record.get("succeeded")
                                                       else f"failed ({record.get('error', '')})"))
            self.findings.set_notes([f"{f.get('file', '')}:{f.get('line', '')}: {f.get('text', '')}"
                                     for f in record.get("findings", []) if f.get("severity") != "note"])
        set_role(self.build_status, tone="secondary" if record.get("succeeded") else "critical")
        self.commands_label.setText("\n".join(" ".join(c) if isinstance(c, list) else str(c)
                                              for c in record.get("commands", [])))

    def _cases_of(self, project) -> list:
        if project.is_attitude():
            return []
        if project.cases:
            return list(project.cases)
        from ..fil.cases import wheel_limits
        from ..fil.interfaces import get
        from ..fil.library import standard_cases
        from ..fil.project import ProjectError, target

        try:
            where = target(self._scenario, project)
        except ProjectError:
            return []
        limits = wheel_limits(where.wheel) if where.wheel is not None else None
        return standard_cases(get(project.interface.kind, project.interface.version), limits)

    def _show_cases(self, project) -> None:
        if project.is_attitude():
            self.tests_note.setText(_ATTITUDE_TESTS)
        elif project.cases:
            self.tests_note.setText("The project's own cases.")
        else:
            self.tests_note.setText("The project has no cases of its own: the interface's standard cases run.")
        verdicts = {r.case.id: r.verdict for r in self._live or self._results.get(project.id, [])}
        rows = []
        for case in self._cases_of(project):
            verdict = verdicts.get(case.id, "")
            word = str(verdict).lower()
            rows.append(Row((case.id, case.title, case.kind, f"{case.duration_s:g}", str(len(case.criteria)),
                             word or "not run"), marks={5: _MARKS[word]} if word in _MARKS else {}))
        self.cases.set_table(_CASE_HEADERS, rows, numeric=(3, 4))

    def _clear_report(self) -> None:
        self.shown_report = None
        self.report_note.setText("Run the tests to see their report.")
        self.summary.set_rows([])
        self.verdicts.set_table(_VERDICT_HEADERS, [])
        self.plot.clear()
        self.export_button.setEnabled(False)

    def show_report(self, report: dict, results=None) -> None:
        """Show ``report`` (a fil_report.json); ``results``, the CaseResults
        it came from, give the plots and Export Evidence...."""
        self.shown_report = report
        self._shown_results = results
        self.report_note.setText(f"Report of {report['summary']['created_utc']}." if results is not None
                                 else "A saved report: its plots are in its HTML page.")
        self.summary.set_rows(report_summary_rows(report))
        self.verdicts.set_table(_VERDICT_HEADERS, report_verdict_rows(report), numeric=(3, 5))
        self.plot.clear()
        self.export_button.setEnabled(results is not None)

    def _on_verdict_chosen(self, row: int) -> None:
        from ..fil import report as fil_report

        report, results = self.shown_report, getattr(self, "_shown_results", None)
        if report is None or results is None or not 0 <= row < len(report["verdicts"]):
            return
        case_id = report["verdicts"][row]["case"]
        result = next((r for r in results if r.case.id == case_id), None)
        case = next((c for c in report["cases"] if c["id"] == case_id), None)
        if result is None or case is None or result.bench is None:
            self.plot.clear()
            return
        drawn = fil_report.plots(result.bench.series, case, self._project.plant_parameters().current_max_A
                                 if self._project is not None else None)
        if drawn:
            self.plot.load(drawn[0])
        else:
            self.plot.clear()

    def _update_buttons(self) -> None:
        busy = self._job is not None
        mine = busy and self._project is not None and self._job_project == self._project.id
        can = self._project is not None and self._folder(self._project) is not None
        self.build_button.setText("Cancel" if mine and not self._job.tests else "Build")
        self.run_button.setText("Stop" if mine and self._job.tests else "Run Tests")
        self.build_button.setEnabled(can and (not busy or (mine and not self._job.tests)))
        attitude = self._project is not None and self._project.is_attitude()
        self.run_button.setEnabled(can and not attitude and (not busy or (mine and self._job.tests)))
        self.fly_button.setVisible(attitude)
        set_off_reason(self.fly_button, attitude and not busy and self._attitude_program() is not None,
                       "Off: build the project first.")

    def _attitude_program(self) -> Path | None:
        """The program of the project shown, from its build in this session."""
        from ..fil.attitude import program_of

        built = self._builds.get(self._project.id)
        return built.programs.get(program_of(self._project)) if built is not None and built.succeeded else None

    def _on_fly(self) -> None:
        program = self._attitude_program()
        if program is not None:
            self.fly_requested.emit(self._project.spacecraft, str(program))

    # ------------------------------------------------------------------ jobs

    def start(self, tests: bool) -> None:
        """Build the project shown (``tests``: then run its cases); a second
        press of the same button cancels."""
        project = self._project
        if self._job is not None:
            if project is not None and self._job_project == project.id and self._job.tests == tests:
                self._job.cancel()
                self.job_line.setText("Cancelling...")
            return
        if self._path_provider is not None:  # saved since the last look: the folder hangs on the new file
            found = self._path_provider()
            self._path = Path(found) if found else None
        if project is None or self._folder(project) is None or (tests and project.is_attitude()):
            return
        if not may_build(project, self._folder(project), self):
            self.job_line.setText("Not built: the project's own build commands were not agreed to.")
            return
        self._job = _Job(self._scenario, project, self._path, tests)
        self._job_project = project.id
        self._live = []
        self._job.progress.connect(self._on_progress)
        self._job.built.connect(self._on_built)
        self._job.case_done.connect(self._on_case)
        self._job.tested.connect(self._on_tested)
        self._job.failed.connect(self._on_failed)
        self._job.cancelled.connect(self._on_cancelled)
        self._job.finished.connect(self._on_finished)
        self.job_line.setText("Looking for the compiler...")
        self._set_badge()
        self._update_buttons()
        start_detached(self._job)

    def wait(self) -> None:
        """Until the job and the file scans end (tests)."""
        for worker in [self._job, *self._scans]:
            if worker is not None:
                worker.wait()

    def _on_progress(self, text: str) -> None:
        self.job_line.setText(text + "...")

    def _set_status(self, project_id: str, status: str) -> None:
        self._statuses[project_id] = status
        self.projects.set_table(_PROJECT_HEADERS, project_rows(self._project_list(), self._statuses))
        ids = [p.id for p in self._project_list()]
        if self._project is not None and self._project.id in ids:
            self.projects.view.selectRow(ids.index(self._project.id))
        self._set_badge()

    def _on_built(self, result) -> None:
        project_id = self._job_project
        self._builds[project_id] = result
        self._set_status(project_id, "Built" if result.succeeded else "Build failed")
        if self._project is not None and self._project.id == project_id:
            self._show_build(result, None)
        warnings = sum(finding.severity == "warning" for finding in result.findings)
        self.job_line.setText(f"The build failed: {result.error}" if not result.succeeded else
                              f"Built, {warnings or 'no'} warning{'' if warnings == 1 else 's'}.")

    def _on_case(self, result) -> None:
        self._live.append(result)
        self.job_line.setText(f"Case {result.case.id}: {str(result.verdict).lower()}")
        if self._project is not None and self._project.id == self._job_project:
            self._show_cases(self._project)

    def _on_tested(self, results) -> None:
        from ..fil import report as fil_report
        from ..fil.interfaces import get
        from ..hashing import file_sha256

        project = next(p for p in self._project_list() if p.id == self._job_project)
        build = self._builds.get(project.id)
        program = build.programs.get("fil_host") if build is not None else None
        context = fil_report.ReportContext(project, (project.devices_on(self._spacecraft(project)) or [""])[0],
                                           get(project.interface.kind, project.interface.version),
                                           file_sha256(program) if program else "",
                                           build.record if build is not None else None, self._scenario.name)
        report = fil_report.build(context, results)
        self._results[project.id], self._reports[project.id] = results, report
        counts = report["summary"]["counts"]
        failed = counts["failed"] + counts["error"]
        self._set_status(project.id, "Failed" if failed or not results else "Passed")
        self.job_line.setText(f"{counts['passed']} passed, {counts['failed']} failed, {counts['error']} with errors.")
        if self._project is not None and self._project.id == project.id:
            self.show_report(report, results)
            self.tabs.setCurrentWidget(self.report_page)

    def _spacecraft(self, project):
        return next(sc for sc in self._scenario.spacecraft if sc.name == project.spacecraft)

    def _on_failed(self, message: str) -> None:
        self.job_line.setText(f"Not started: {message}")
        set_role(self.job_line, tone="critical")

    def _on_cancelled(self) -> None:
        self.job_line.setText("Cancelled.")

    def _on_finished(self) -> None:
        self._job = None
        self._job_project = None
        self._live = []
        self._set_badge()
        self._update_buttons()

    # ------------------------------------------------------------------ reports

    def _on_open_report(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Open a firmware test report", "", "Reports (fil_report.json)")
        if path:
            self.open_report(Path(path))

    def open_report(self, path: Path) -> str:
        """Show the report at ``path``; "" or the reason it cannot be read."""
        from ..fil import report as fil_report

        try:
            report = fil_report.read(path)
        except fil_report.ReportError as exc:
            self.report_note.setText(f"Cannot show {path.name}: {exc}")
            return str(exc)
        self.tabs.setEnabled(True)
        self.tabs.setCurrentWidget(self.report_page)
        self.show_report(report, None)
        return ""

    def _on_export(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Export the evidence into this folder")
        if folder:
            self.export_evidence(Path(folder))

    def export_evidence(self, folder: Path) -> list:
        """Write the shown report's evidence into ``folder`` (design section 9.5)."""
        from ..fil import report as fil_report
        from ..fil.interfaces import get
        from ..schema.scenario import scenario_text

        project, report, results = self._project, self.shown_report, getattr(self, "_shown_results", None)
        if project is None or report is None or results is None:
            return []
        build = self._builds.get(project.id)
        written = fil_report.write_evidence(folder, report, results,
                                            get(project.interface.kind, project.interface.version),
                                            build_record=build.record if build is not None else None,
                                            scenario_as_run=scenario_text(self._scenario),
                                            drive_current_max_A=getattr(project.plant_parameters(), "current_max_A", None))
        self.report_note.setText(f"Wrote {len(written)} files to {folder}.")
        return written
