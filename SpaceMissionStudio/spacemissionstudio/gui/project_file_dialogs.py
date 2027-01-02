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
"""File › **Export project...** and File › **Import project...** in the
app (backlog PROJ-04; decisions PROJ-14 to PROJ-17): the project file
(``.smsproj``, :mod:`spacemissionstudio.project_file`) without the
command line.

- :class:`ProjectExportDialog` asks for the folder whose scenarios go in
  the file, the file, and whether each scenario's last run goes with them
  (off by default, as ``project export`` without ``--results``).
- :class:`ProjectJob` exports or imports in a worker thread. An export
  reports its progress after each scenario and stops at the next one when
  cancelled; it then leaves no file. An import is not cancelled: every
  check runs before a file lands, and the files then move in one step
  (decision PROJ-15).
- :class:`ProjectImportReport` shows what an import wrote (a value
  sheet) and what needs a look (a :class:`~.value_sheet.NoteList`): older
  scenarios, plugins, reference data, references missing at the export,
  script blocks, and files from outside the folder that now sit in it.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from . import file_places
from .feedback import clear_dialog_error, show_dialog_error
from .theme import FIELD_WIDTH, SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import ScrollBody

FOLDER_WIDTH_PX = 420  # [px] the import report's folder; a longer one is cut in its middle

RESULTS_TIP = ("Also put each scenario's last saved run (Run › History) in the file. Off by default: the "
               "runs can be large, and the receiver can run the scenarios again.")


class _Cancelled(Exception):
    """Raised from the export's progress callback when Cancel was asked."""


class ProjectJob(QThread):
    """One export or import of a project file, off the GUI thread.

    ``kind`` is ``"export"`` (``kwargs`` of
    :func:`project_file.export_project`) or ``"import"`` (of
    :func:`project_file.import_project`). ``finished_ok`` gives the
    report, ``failed`` the reason (nothing written), ``cancelled`` says an
    export stopped (nothing written)."""

    progress = Signal(int, int)  # scenarios done, scenarios in all
    finished_ok = Signal(object)  # project_file.ExportReport or ImportReport
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, kind: str, parent: QObject | None = None, **kwargs) -> None:
        super().__init__(parent)
        self.kind = kind
        self._kwargs = kwargs
        self._cancel = False

    @property
    def source(self) -> Path | None:
        """The project file an import reads."""
        return self._kwargs.get("path")

    @property
    def cancellable(self) -> bool:
        return self.kind == "export"

    def request_cancel(self) -> None:
        """Stop an export before its next scenario; an import ignores it."""
        self._cancel = self.cancellable

    def _progress(self, done: int, total: int) -> None:
        if self._cancel:
            raise _Cancelled
        self.progress.emit(done, total)

    def run(self) -> None:
        from .. import project_file

        try:
            if self.kind == "export":
                report = project_file.export_project(progress=self._progress, **self._kwargs)
            else:
                report = project_file.import_project(**self._kwargs)
        except _Cancelled:
            self.cancelled.emit()
        except project_file.ProjectFileError as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 -- said in the window, which stays usable
            self.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.finished_ok.emit(report)


PATH_FIELD_MIN_PX = FIELD_WIDTH["choice"] * 3 // 2  # [px] room for a usual path (visual sweep VS-15)


def _show_path_start(edit: QLineEdit, text: str) -> None:
    """A path set from outside shows its start ("/home/...", not
    "cemissionstudio/..."); the whole path is the tooltip (VS-15)."""
    edit.setToolTip(text)
    if not edit.hasFocus():
        edit.setCursorPosition(0)


def _path_row(edit: QLineEdit, browse) -> QHBoxLayout:
    edit.setMinimumWidth(PATH_FIELD_MIN_PX)
    edit.textChanged.connect(lambda text: _show_path_start(edit, text))
    row = QHBoxLayout()
    row.setSpacing(SPACE["sm"])
    row.addWidget(edit, 1)
    button = QPushButton("Browse...")
    button.clicked.connect(browse)
    row.addWidget(button)
    return row


class ProjectExportDialog(QDialog):
    """The choices of File › Export project...: the folder, the project
    file (by default ``<folder>/<folder name>.smsproj``) and the results
    check box. :meth:`choices` gives them after Export."""

    def __init__(self, folder: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        from .. import project_file

        self._suffix = project_file.SUFFIX
        self._out_chosen = False  # the user chose the file: a new folder keeps it
        self.setWindowTitle("Export Project")
        layout = QVBoxLayout(self)
        intro = set_role(QLabel("Put every scenario of one folder in a project file, with the files they name and "
                                "their change histories, to send it or to keep it."), tone="secondary")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        form = QFormLayout()
        self.folder_edit = QLineEdit()
        self.folder_edit.setAccessibleName("Folder of the scenarios")
        self.folder_edit.setPlaceholderText("The folder whose scenarios go in the file")
        self.folder_edit.textEdited.connect(self._on_folder_edited)
        form.addRow("Scenarios in", _path_row(self.folder_edit, self._browse_folder))
        self.out_edit = QLineEdit()
        self.out_edit.setAccessibleName("Project file")
        self.out_edit.setPlaceholderText(f"name{self._suffix}")
        self.out_edit.textEdited.connect(self._on_out_edited)
        form.addRow("Project file", _path_row(self.out_edit, self._browse_out))
        self.results_check = QCheckBox("Include the last run of each scenario")
        self.results_check.setToolTip(RESULTS_TIP)
        form.addRow("", self.results_check)
        layout.addLayout(form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Export")
        self.buttons.accepted.connect(self._on_accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        if folder is not None:
            self.set_folder(Path(folder))
        self.resize(560, self.sizeHint().height())  # [px]

    def set_folder(self, folder: Path) -> None:
        """Use ``folder``; the file follows it until the user chose one."""
        self.folder_edit.setText(str(folder))
        self._on_folder_edited(str(folder))

    def _on_folder_edited(self, text: str) -> None:
        if not self._out_chosen and text.strip():
            from .. import project_file

            self.out_edit.setText(str(project_file.project_path(Path(text.strip()))))
        clear_dialog_error(self)

    def _on_out_edited(self, _text: str) -> None:
        self._out_chosen = True
        clear_dialog_error(self)

    def _browse_folder(self) -> None:
        name = QFileDialog.getExistingDirectory(self, "Export the scenarios of this folder",
                                                self.folder_edit.text() or str(file_places.home()))
        if name:
            self.set_folder(Path(name))

    def _browse_out(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Project file", self.out_edit.text() or str(file_places.home()),
                                              f"Project file (*{self._suffix})")
        if name:
            if not name.endswith(self._suffix):
                name += self._suffix
            self.out_edit.setText(name)
            self._on_out_edited(name)

    def choices(self) -> tuple[Path, Path, bool]:
        """``(folder, project file, include results)``."""
        return (Path(self.folder_edit.text().strip()), Path(self.out_edit.text().strip()),
                self.results_check.isChecked())

    def _on_accept(self) -> None:
        folder, out, _results = self.choices()
        if not self.folder_edit.text().strip() or not folder.is_dir():
            show_dialog_error(self, "Choose a folder that holds the scenarios.")
            return
        if not self.out_edit.text().strip() or out.suffix != self._suffix:
            show_dialog_error(self, f"The project file's name ends in {self._suffix}.")
            return
        self.accept()


class ProjectImportReport(QDialog):
    """What an import wrote and what needs a look; not modal. **Open
    Scenario...** (``open_requested``) chooses a scenario of the folder."""

    open_requested = Signal(object)  # the folder

    def __init__(self, report, source: Path | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Project imported")
        self.folder = Path(report.folder)
        outer = QVBoxLayout(self)
        # The report scrolls on a small screen, the buttons stay (audit 2026-12 VC-02: 517 px of height, more
        # than a 1280 x 720 screen has at UI scale 150 %, and its note lists were squeezed until cut off).
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["md"])
        self.sheet = ValueSheet("The import", [
            ("Project file", Path(source).name if source is not None else "", ""),
            ("Folder", str(self.folder), ""),
            ("Scenarios", str(len(report.scenarios)), ""),
            ("Files", str(report.files), ""),
        ])
        # A long folder is cut in its middle, whole in its tooltip: on one line it made the dialog wider than
        # the screen (882 px on Windows CI, 853 px of room at UI scale 150 %; audit 2026-12 VC-02).
        folder_label = self.sheet.value_labels[1]
        folder_label.setText(folder_label.fontMetrics().elidedText(str(self.folder), Qt.TextElideMode.ElideMiddle,
                                                                   FOLDER_WIDTH_PX))
        folder_label.setToolTip(str(self.folder))
        layout.addWidget(self.sheet)
        self.scenarios = NoteList("note", report.scenarios, fold_after=8)
        layout.addWidget(set_role(QLabel("Scenarios"), tone="secondary"))
        layout.addWidget(self.scenarios)
        layout.addWidget(set_role(QLabel("Needs a look"), tone="secondary"))
        self.notes = NoteList("finding", report.notes(), empty="Nothing: the project opens as it was exported.")
        layout.addWidget(self.notes)
        self.moved = NoteList("note", [f"from outside the folder, now in it: {line}" for line in report.retargeted])
        layout.addWidget(self.moved)
        layout.addStretch(1)
        outer.addWidget(ScrollBody(body), 1)
        layout = outer
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.open_button = buttons.addButton("Open Scenario...", QDialogButtonBox.ButtonRole.ActionRole)
        self.open_button.clicked.connect(self._on_open)
        buttons.rejected.connect(self.close)
        layout.addWidget(buttons, 0, Qt.AlignmentFlag.AlignRight)
        self.resize(560, self.sizeHint().height())  # [px]

    def _on_open(self) -> None:
        self.open_requested.emit(self.folder)

    def text(self) -> str:
        """The report as lines, for copying and tests."""
        return "\n".join(filter(None, (self.scenarios.text(), self.notes.text(), self.moved.text())))
