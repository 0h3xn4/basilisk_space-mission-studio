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

"""Run › Run, the section "NASA cFS" (docs/models/cfs.md): whether the next
run has the flight software of a spacecraft on the Software Bus of a cFS that
runs on this computer, a test of the connection, and the files for the cFS.

These belong to the run, not to the scenario file, so a scenario from another
person never opens a connection (decision GL-8). The app remembers the ports
for the user, but not that the link is on.
"""

from __future__ import annotations

import hashlib
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from PySide6.QtCore import QSettings, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..cfs.files import files_text
from ..cfs.session import ADDRESS, COMMAND_PORT, NOT_INSTALLED, TELEMETRY_PORT, CfsLink
from ..ground_link import extension
from . import file_places
from .background_threads import FIRST_IMPORTS, start_detached
from .ground_link_process import LinkWorker
from .theme import SPACE, set_role
from .widgets import ComboBox, SpinBox, connect_while_alive, set_off_reason

_GROUP = "cfs"
_COPY_PORT = 2235
_TEST_S = 2.0  # [s] to wait for cFS in the test of the connection
MODES = ("single", "sil")  # the kinds of run that can have a cFS


@dataclass
class CfsRun:
    """What the next run flies."""

    scenario: object | None = None  # None while it does not validate
    base_dir: str | None = None
    key: str = ""  # the scenario's identity, for the folder of its files
    plan: object | None = None  # the operations.plan.Plan of Analyses › Plan, when it is of this scenario
    programs: dict[str, str] = field(default_factory=dict)  # spacecraft -> its flight software program, in SIL mode


def _settings() -> QSettings:
    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def time_text(seconds: float) -> str:
    """A duration in words: "15 min", "1 h 12 min", "40 s"."""
    minutes, rest = divmod(round(seconds), 60)
    if minutes < 2:
        return f"{round(seconds)} s"
    minutes += rest >= 30
    hours, minutes = divmod(minutes, 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


def write_child(scenario_dict: dict, folder: str, spacecraft: str, base_dir: str | None, program: str | None,
                plan: dict | None, results) -> None:
    """In a process of its own: write the files, and put how many they are."""
    from ..cfs.errors import CfsError
    from ..cfs.files import write_files
    from ..operations.plan import Plan
    from ..schema.scenario import Scenario

    try:
        results.put(("ok", len(write_files(Scenario.from_dict(scenario_dict), folder, spacecraft, base_dir, program,
                                           None if plan is None else Plan.from_dict(plan)))))
    except CfsError as exc:
        results.put(("error", str(exc)))
    except Exception as exc:  # noqa: BLE001 -- any failure of the build is said with its text, never raised
        results.put(("error", f"The scenario could not be built: {exc or type(exc).__name__}"))


class _Test(QThread):
    """Asks cFS for its state, off the GUI thread: it waits for the answer."""

    answered = Signal(object, str)  # cfs.control.CfsStatus or None, and why there is none

    def __init__(self, link: CfsLink) -> None:
        super().__init__()  # no parent: background_threads.start_detached
        self._link = link

    def run(self) -> None:
        from ..cfs.errors import CfsError

        try:
            with FIRST_IMPORTS:  # Basilisk is loaded here, not with an import of another thread
                from ..cfs import describe
            found, problem = describe.status(self._link), ""
        except (CfsError, ImportError) as exc:
            found, problem = None, str(exc)
        self.answered.emit(found, problem)


class CfsSection(QWidget):
    """The section (module docstring)."""

    how_to_requested = Signal()  # show the how-to of the manual
    switched = Signal()  # on or off

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._run_of: Callable[[], CfsRun] = CfsRun
        self._worker: LinkWorker | None = None
        self._test: _Test | None = None
        self._repeat = ""  # the record that the next runs repeat
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, SPACE["md"], 0, 0)  # as a section of the Run page (LK-15)
        layout.setSpacing(SPACE["sm"])
        layout.addWidget(set_role(QLabel("NASA cFS"), role="section-title"))
        layout.addWidget(_note("Puts the messages of the flight software on the Software Bus of a cFS (core Flight System) "
                               "that you started on this computer, and takes the commands of its apps. The results stay the "
                               "same until a command changes them."))
        self.on_check = QCheckBox("Connect the run to cFS")
        self.on_check.setToolTip("The next runs are connected until you turn it off. It is off when the app starts.")
        layout.addWidget(self.on_check)
        layout.addWidget(self._build_repeat())
        self.options = QWidget()
        options = QVBoxLayout(self.options)
        options.setContentsMargins(0, 0, 0, 0)
        options.setSpacing(SPACE["sm"])
        self._form = QFormLayout()
        options.addLayout(self._form)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
        self._build_options()
        layout.addWidget(self.options)
        layout.addWidget(self._build_files())
        self._recall()
        set_off_reason(self.on_check, extension.installed(), NOT_INSTALLED)
        for signal in (self.on_check.toggled, self.copy_check.toggled, self.plan_files_check.toggled):
            signal.connect(lambda *_args: self._show())
        for signal in (self.command_spin.valueChanged, self.telemetry_spin.valueChanged):
            signal.connect(lambda *_args: self._say_test(""))
        self.on_check.toggled.connect(self._on_switched)
        self.spacecraft_combo.currentIndexChanged.connect(lambda _index: self.refresh())
        self._show()

    # -- its parts ------------------------------------------------------------------------------
    def _build_options(self) -> None:
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setToolTip("One spacecraft of a run can have its flight software on the bus.")
        self._form.addRow("Spacecraft", self.spacecraft_combo)
        self.command_spin = _port(COMMAND_PORT, f"The port at which the app CI_LAB of cFS takes the messages, on this computer "
                                                f"({ADDRESS}). The sample mission of cFS has {COMMAND_PORT}.")
        self._form.addRow("Port of CI_LAB", self.command_spin)
        self.telemetry_spin = _port(TELEMETRY_PORT, "The port to which the app TO_LAB of cFS sends the messages. The sample "
                                                    f"mission of cFS has {TELEMETRY_PORT}.")
        self._form.addRow("Port of TO_LAB", self.telemetry_spin)
        row, line = QWidget(), QHBoxLayout()
        row.setLayout(line)
        line.setContentsMargins(0, 0, 0, 0)
        self.copy_check = QCheckBox("Send a copy of each message to port")
        self.copy_check.setToolTip("For a ground tool, because TO_LAB can send to one program only. sms_cfs.xtce.xml of the "
                                   "files describes the messages.")
        self.copy_spin = _port(_COPY_PORT, "The ground tool listens at this port, on this computer.")
        line.addWidget(self.copy_check)
        line.addWidget(self.copy_spin)
        line.addStretch(1)
        self._form.addRow("Ground tool", row)
        self.plan_check = QCheckBox("Start them with the run")
        self.plan_check.setToolTip("The app SC (Stored Command) of cFS loads the commands of the plan and starts them with the run. "
                                   "Build your cFS with the files for the plan first.")
        self._form.addRow("Commands of the plan", self.plan_check)
        test, line = QWidget(), QHBoxLayout()
        test.setLayout(line)
        line.setContentsMargins(0, 0, 0, 0)
        self.test_button = QPushButton("Test the connection")
        self.test_button.setToolTip("Ask cFS for its version and its count of apps.")
        self.test_button.clicked.connect(self.test_connection)
        self.test_label = QLabel()
        self.test_label.setWordWrap(True)
        line.addWidget(self.test_button)
        line.addWidget(self.test_label, 1)
        self.options.layout().addWidget(test)
        self.time_label = _note("")
        self.options.layout().addWidget(self.time_label)

    def _build_repeat(self) -> QWidget:
        part = QWidget()
        row = QHBoxLayout(part)
        row.setContentsMargins(0, 0, 0, 0)
        self.repeat_label = QLabel()
        self.repeat_label.setWordWrap(True)
        self.forget_button = QPushButton("Do not repeat it")
        self.forget_button.setToolTip("The next run is one of the scenario alone, unless you connect it to cFS.")
        self.forget_button.clicked.connect(lambda: self.set_repeat("", ""))
        row.addWidget(self.repeat_label, 1)
        row.addWidget(self.forget_button)
        self.repeat_part = part
        part.setVisible(False)
        return part

    def _build_files(self) -> QWidget:
        part = QWidget()
        column = QVBoxLayout(part)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["xs"])
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        self.write_button = QPushButton("Write files for cFS...")
        self.write_button.setToolTip("Choose a folder and write the steps to build cFS, its schedule entry, the messages as C "
                                     "headers and as XTCE, and the lists of commands and parameters.")
        self.write_button.clicked.connect(self._on_write)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self._on_cancel)
        self.folder_button = QPushButton("Open folder")
        self.folder_button.setToolTip("Open the folder with the files. README.txt says what to do with them.")
        self.folder_button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.folder))))
        self.how_to_button = QPushButton("How to connect a run to cFS")
        self.how_to_button.clicked.connect(lambda: self.how_to_requested.emit())
        for widget in (self.write_button, self.cancel_button, self.folder_button, self.how_to_button):
            row.addWidget(widget)
        row.addStretch(1)
        column.addLayout(row)
        self.plan_files_check = QCheckBox("With the commands of the plan")
        self.plan_files_check.setToolTip("The command schedule of Analyses › Plan becomes stored commands of the app SC of cFS.")
        column.addWidget(self.plan_files_check)
        self.files_label = _note("")
        column.addWidget(self.files_label)
        self.cancel_button.setVisible(False)
        return part

    # -- the run --------------------------------------------------------------------------------
    @property
    def wanted(self) -> bool:
        """The next run has a cFS, or repeats the record of one."""
        return self.on_check.isChecked() or bool(self._repeat)

    @property
    def repeats(self) -> bool:
        return bool(self._repeat)

    def set_repeat(self, record: str, run_name: str) -> None:
        """The next runs repeat the messages of ``run_name``, from its ``record``; "": they do not."""
        self._repeat = record
        if record:
            self.on_check.setChecked(False)
        self.repeat_label.setText(f"The next run repeats the messages that cFS sent in {run_name}. It needs no cFS, and does not "
                                  "wait for real time.")
        self.repeat_part.setVisible(bool(record))
        self.switched.emit()

    def _on_switched(self, on: bool) -> None:
        if on and self._repeat:
            self.set_repeat("", "")
        self.switched.emit()

    def settings(self) -> CfsLink:
        """The link of the next run. ValueError when the ports do not fit."""
        if self._repeat:
            return CfsLink(repeat=self._repeat)
        return CfsLink(self.spacecraft_combo.currentText() or None, self.command_spin.value(), self.telemetry_spin.value(),
                       self.copy_spin.value() if self.copy_check.isChecked() else None, start_plan=self.plan_check.isChecked())

    def remember(self) -> None:
        """Keep the ports for the user's next session, but not that the link is on."""
        settings = _settings()
        settings.beginGroup(_GROUP)
        for name, value in (("command_port", self.command_spin.value()), ("telemetry_port", self.telemetry_spin.value()),
                            ("copy", self.copy_check.isChecked()), ("copy_port", self.copy_spin.value())):
            settings.setValue(name, value)
        settings.endGroup()

    def _recall(self) -> None:
        settings = _settings()
        settings.beginGroup(_GROUP)
        for name, spin in (("command_port", self.command_spin), ("telemetry_port", self.telemetry_spin),
                           ("copy_port", self.copy_spin)):
            try:
                spin.setValue(int(settings.value(name, spin.value())))
            except (TypeError, ValueError):
                continue
        self.copy_check.setChecked(str(settings.value("copy", False)).lower() == "true")
        settings.endGroup()

    def _show(self) -> None:
        """What the choices leave to choose."""
        self.options.setVisible(self.on_check.isChecked())
        self.copy_spin.setEnabled(self.copy_check.isChecked())
        self.refresh()

    # -- the test of the connection ---------------------------------------------------------------
    def test_connection(self) -> None:
        """Ask cFS for its state; the answer comes beside the button."""
        if self._test is not None:
            return
        try:
            link = CfsLink(command_port=self.command_spin.value(), telemetry_port=self.telemetry_spin.value(), connect_s=_TEST_S)
        except ValueError as exc:
            self._say_test(f"Not tested: {exc}.", "critical")
            return
        self._test = test = _Test(link)
        connect_while_alive(test.answered, self._on_answer)
        self.test_button.setEnabled(False)
        self._say_test("Asking cFS...")
        start_detached(test)

    def _on_answer(self, found, problem: str) -> None:
        from ..cfs.control import SLOW_S

        self._test = None
        self.test_button.setEnabled(True)
        if found is None or not found.connected:
            self._say_test(problem or found.problem, "critical")
        elif found.answer_s > SLOW_S:
            self._say_test(f"{found.text()}. This is slow: its schedule has no entry for each tick. Write files for cFS has the "
                           "entry.", "warning")
        else:
            self._say_test(f"{found.text()}.", "success")

    def _say_test(self, text: str, tone: str = "secondary") -> None:
        self.test_label.setText(text)
        set_role(self.test_label, tone=tone)

    # -- the files ------------------------------------------------------------------------------
    def set_run_provider(self, run_of: Callable[[], CfsRun]) -> None:
        """``run_of()`` gives what the next run flies."""
        self._run_of = run_of

    def _folder_key(self, run: CfsRun) -> str:
        return f"{_GROUP}/folder_{hashlib.sha256(run.key.encode()).hexdigest()[:32]}"

    @property
    def folder(self) -> Path | None:
        """Where the files of this scenario were written last."""
        text = str(_settings().value(self._folder_key(self._run_of()), "") or "")
        return Path(text) if text and Path(text).is_dir() else None

    def refresh(self) -> None:
        """Say again how long a run takes and whether the files fit. Called when the page shows and after a change."""
        if not self.isVisible():
            return
        run = self._run_of()
        self._show_spacecraft(run.scenario)
        self._show_time(run.scenario)
        if self._worker is not None:
            return
        folder, text = self.folder, ""
        set_off_reason(self.plan_files_check, run.plan is not None, "Analyses › Plan has no plan for this scenario.")
        self.folder_button.setVisible(folder is not None)
        if folder is not None and run.scenario is not None:
            text = files_text(folder, run.scenario, self.spacecraft_combo.currentText(),
                              run.programs.get(self.spacecraft_combo.currentText()), self._plan_of(run))
        self._say(text or "Not written yet for this scenario.")
        set_off_reason(self.write_button, run.scenario is not None, "The scenario has errors: the Problems panel lists them.")

    def _plan_of(self, run: CfsRun):
        """The plan that the files have."""
        return run.plan if self.plan_files_check.isChecked() else None

    def _show_spacecraft(self, scenario) -> None:
        names = [spacecraft.name for spacecraft in scenario.spacecraft] if scenario is not None else []
        combo = self.spacecraft_combo
        if names and names != [combo.itemText(k) for k in range(combo.count())]:
            shown = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            combo.setCurrentIndex(max(0, combo.findText(shown)))
            combo.blockSignals(False)
        self._form.setRowVisible(combo, len(names) > 1)

    def _show_time(self, scenario) -> None:
        text = "A run with cFS takes as long as its simulated time"
        if scenario is not None:
            seconds = scenario.sim_settings.duration_days * 86400.0  # [s]
            text += f": {time_text(seconds)}"
            if seconds < 86400.0:
                text += f", until {time.strftime('%H:%M', time.localtime(time.time() + seconds))} when you start it now"
        self.time_label.setText(f"{text}.")

    def _say(self, text: str, refused: bool = False) -> None:
        self.files_label.setText(text)
        set_role(self.files_label, tone="critical" if refused else "secondary")

    def _on_write(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Folder for the files for cFS",
                                                  str(self.folder or self._run_of().base_dir or file_places.home()))
        if chosen:
            self.write_files(chosen)

    def write_files(self, folder: str) -> None:
        """Write the files into ``folder``, in a process of their own."""
        run = self._run_of()
        if run.scenario is None or self._worker is not None:
            return
        self._show_spacecraft(run.scenario)
        spacecraft, plan = self.spacecraft_combo.currentText(), self._plan_of(run)
        worker = self._worker = LinkWorker(write_child, (run.scenario.to_dict(), folder, spacecraft, run.base_dir,
                                                         run.programs.get(spacecraft), None if plan is None else plan.to_dict()))
        connect_while_alive(worker.finished_ok, self._on_written)
        connect_while_alive(worker.failed, self._on_failed)
        self._writing = (self._folder_key(run), folder)
        self.write_button.setEnabled(False)
        self.cancel_button.setVisible(True)
        self._say("Building the scenario and writing the files...")
        start_detached(worker)

    def _ended(self) -> None:
        self._worker = None
        self.cancel_button.setVisible(False)
        self.write_button.setEnabled(True)

    def _on_written(self, _count: int) -> None:
        if self._worker is None:
            return
        self._ended()
        _settings().setValue(*self._writing)
        self.refresh()

    def _on_failed(self, reason: str) -> None:
        if self._worker is None:
            return
        self._ended()
        self._say(f"Not written: {reason}", refused=True)

    def _on_cancel(self) -> None:
        if self._worker is not None:
            self._worker.request_cancel()
            self._ended()
            self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh()


def _note(text: str) -> QLabel:
    label = set_role(QLabel(text), tone="secondary")
    label.setWordWrap(True)
    return label


def _port(value: int, tip: str) -> SpinBox:
    spin = SpinBox()
    spin.setRange(1, 65535)
    spin.setValue(value)
    spin.setToolTip(tip)
    return spin
