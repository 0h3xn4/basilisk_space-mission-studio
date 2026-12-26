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

"""Replay a recorded SIL run offline (review FSW-UX-11, slice SW-08).

A recorded run (``sil.trace``) is replayed by its own program, without
the simulation: ``<program> replay inputs.trace replayed.trace --expect
outputs.trace``. The panel runs that command in a QProcess (the GUI
thread never waits) and shows its outcome and output. It gives the same
command to copy, to run under a debugger in a terminal.
"""

from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from ..hashing import file_sha256
from ..sil import trace
from .theme import SPACE, mono_font, set_role


def command_text(command: list[str]) -> str:
    """``command`` as one line to paste into this system's shell."""
    if sys.platform == "win32":
        return subprocess.list2cmdline(command)
    return shlex.join(command)


def replay_refusal(report) -> str:
    """Why the run of ``report`` cannot be replayed, or "" when it can: it
    was not recorded, its traces are gone, or its program changed after
    the run (it is the program the user trusted for the run)."""
    if report is None or not report.trace_dir:
        return "This run was not recorded."
    folder = Path(report.trace_dir)
    if not (folder / "inputs.trace").is_file() or not (folder / "outputs.trace").is_file():
        return f"The record of this run is gone from {folder}."
    program = Path(report.binary)
    try:
        changed = file_sha256(program) != report.binary_sha256
    except OSError:
        return f"{program} is gone."
    if changed:
        return f"{program.name} changed after the run: run it in the loop again to record the new build."
    return ""


class SilReplayPanel(QWidget):
    """Where a SIL run was recorded, with **Replay Offline** and **Copy
    Replay Command**, then the replay's outcome and output."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.report = None
        self.process: QProcess | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, SPACE["xs"])
        row = QHBoxLayout()
        self.record_label = QLabel("")
        self.record_label.setWordWrap(True)
        self.record_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        set_role(self.record_label, tone="secondary")
        row.addWidget(self.record_label, 1)
        self.replay_button = QPushButton("Replay Offline")
        self.replay_button.setToolTip("Run the program again on the recorded inputs, without the simulation, and "
                                      "compare its answers with those of the run.")
        self.replay_button.clicked.connect(self._on_replay)
        row.addWidget(self.replay_button)
        self.copy_button = QPushButton("Copy Replay Command")
        self.copy_button.setToolTip("The same command, to run in a terminal or under a debugger "
                                    "(gdb --args, lldb --).")
        self.copy_button.clicked.connect(self.copy_command)
        row.addWidget(self.copy_button)
        layout.addLayout(row)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setVisible(False)
        layout.addWidget(self.status_label)
        self.output_view = QPlainTextEdit()
        self.output_view.setReadOnly(True)
        self.output_view.setTabChangesFocus(True)
        self.output_view.setFont(mono_font())  # the replay's table of ports lines up
        self.output_view.setMaximumHeight(160)
        self.output_view.setVisible(False)
        layout.addWidget(self.output_view)
        self.set_report(None)

    def command(self) -> list[str]:
        """The replay command of the report's run ([] without a record)."""
        if self.report is None or not self.report.trace_dir:
            return []
        return trace.replay_command(self.report.binary, Path(self.report.trace_dir))

    def set_report(self, report) -> None:
        """Shows the record of ``report`` (a SilReport, or None)."""
        self._stop()
        self.report = report
        recorded = report is not None and bool(report.trace_dir)
        self.setVisible(recorded)
        self.record_label.setText(f"Recorded in {report.trace_dir}" if recorded else "")
        self.replay_button.setEnabled(recorded)
        self.copy_button.setEnabled(recorded)
        self.status_label.setVisible(False)
        self.output_view.clear()
        self.output_view.setVisible(False)

    def copy_command(self) -> None:
        QGuiApplication.clipboard().setText(command_text(self.command()))

    def _on_replay(self) -> None:
        refusal = replay_refusal(self.report)
        if refusal:
            self.output_view.clear()
            self.output_view.setVisible(False)
            self._show_status(refusal, "critical")
            return
        command = self.command()
        self._stop()
        self.output_view.clear()
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.setWorkingDirectory(str(Path(self.report.binary).parent))
        self.process.finished.connect(self._on_finished)
        self.process.errorOccurred.connect(self._on_error)
        self.replay_button.setEnabled(False)
        self._show_status("Replaying the recorded inputs...", "secondary")
        self.process.start(command[0], command[1:])

    def wait_for_replay(self, timeout_ms: int = 60000) -> None:
        """Waits for a replay to end (for tests and scripts)."""
        if self.process is not None:
            self.process.waitForFinished(timeout_ms)

    def _output(self) -> str:
        if self.process is None:
            return ""
        return bytes(self.process.readAll().data()).decode("utf-8", "replace")

    def _on_finished(self, code: int, status) -> None:
        text = self._output()
        self.output_view.setPlainText(text)
        self.output_view.setVisible(bool(text.strip()))
        self.replay_button.setEnabled(True)
        if status == QProcess.ExitStatus.NormalExit and code == 0:
            self._show_status("Replay done: the program gave the same answers as in the run.", "normal")
        elif status == QProcess.ExitStatus.NormalExit and code == 1:
            self._show_status("Replay done: some answers differ from the run (below).", "caution")
        else:
            self._show_status(f"The replay failed (exit status {code}). A program that is not an export's "
                              "fsw_host or fsw_adapter_host may not replay traces.", "critical")

    def _on_error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self.replay_button.setEnabled(True)
            self._show_status(f"The replay did not start: {self.process.errorString()}", "critical")

    def _show_status(self, text: str, tone: str) -> None:
        self.status_label.setText(text)
        set_role(self.status_label, tone=tone)
        self.status_label.setVisible(True)

    def _stop(self) -> None:
        if self.process is not None and self.process.state() != QProcess.ProcessState.NotRunning:
            self.process.kill()
            self.process.waitForFinished(2000)
        self.process = None
