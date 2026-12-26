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
"""The reference data panel, shown in the Reference data dialog: every
reference data file the tool uses, and the only
places it downloads (UX/UI guidelines, "offline and closed operation").

The table lists each file's kind, status, the dates it covers, its
source, SHA-256 and install time (:func:`engine.reference_data.inventory`,
local reads only; out-of-date files are flagged). A download starts only
from the Download menu, after a prompt that names the source, the files
and their size; afterwards the panel says what changed. Space weather and
Earth orientation files can also be imported from local files and rolled
back to the previous version.

The table is a :class:`gui.data_table.DataTable` (UI audit B4, UI-49):
each status is a word with its status icon ("Present", "Out of date"),
a file without dates shows "–" under Covers (the column is hidden when no
file has dates), and the columns fit the window at 1280 x 720 without a
horizontal scroll bar (``DataTable.set_fit_width``, UI audit B9): a long
name, date range or source is elided, and whole on hover; no heading is
cut.
"""

from __future__ import annotations

import atexit
import logging
from collections.abc import Callable

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (QFileDialog, QHBoxLayout, QLabel, QMenu, QMessageBox, QPushButton, QToolButton,
                               QVBoxLayout, QWidget)

from .. import network
from ..engine import reference_data
from .background_threads import FIRST_IMPORTS, start_detached
from .data_table import DataTable, Row

_logger = logging.getLogger(__name__)
_COLUMNS = ["Kind", "File", "Status", "Covers", "SHA-256", "Installed", "Source"]
_NO_DATES = "–"  # a file whose data have no dates (a SPICE kernel, a gravity field)
# A file's status: the word shown, its icon and the icon's and the word's inks (never colour alone).
STATUS_SHOWN = {
    "ok": ("Present", "circle-check", "status.normal", "status.normal.text"),
    "missing": ("Missing", "circle-x", "status.critical", "status.critical.text"),
    "out of date": ("Out of date", "triangle-alert", "status.caution", "status.caution.text"),
    reference_data.NOT_DOWNLOADED: ("Not downloaded", "circle-minus", "text.secondary", "text.secondary"),
}


def status_text(status: str) -> str:
    """A status as the panel words it ("ok" -> "Present")."""
    return STATUS_SHOWN[status][0] if status in STATUS_SHOWN else status[:1].upper() + status[1:]


def kind_text(kind: str) -> str:
    """A kind as the panel shows it: its first letter capitalised ("gravity field" -> "Gravity field")."""
    return kind[:1].upper() + kind[1:]


NOT_READ = object()  # DataPanelWidget.basilisk_version before a child process has read it


_readers: set = set()  # the reads running (_InventoryWorker and the warm-ups), until each ends
_start_up_read: tuple | None = None  # (files, Basilisk version) of this process's first start-up read


def _remember_start_up_read(files: list, basilisk_version) -> None:
    """Keep this process's first start-up read, and parse the space-weather
    file and load plotly's figure classes and Basilisk here now that the
    window is settled (:class:`_SpaceWeatherWarmUp`, :class:`_FigureWarmUp`,
    :class:`_BasiliskWarmUp`)."""
    global _start_up_read
    _start_up_read = (files, basilisk_version)
    _start(_SpaceWeatherWarmUp())
    _start(_FigureWarmUp())
    _start(_BasiliskWarmUp())


def _start(thread: QThread) -> None:
    """Start ``thread``, kept in ``_readers`` until it ends: not a widget's
    child, so a widget deleted mid-run does not destroy it (Qt aborts)."""
    _readers.add(thread)
    thread.finished.connect(lambda: _readers.discard(thread))
    thread.start()


@atexit.register
def _stop_readers() -> None:
    """A read still running at exit is ended, not destroyed mid-run."""
    for reader in list(_readers):
        reader.stop()
        reader.wait()


class _SpaceWeatherWarmUp(QThread):
    """Parses the bundled space-weather file once, in this process (M9):
    checking a scenario's dates needs it, and the first scenario opened
    paid 0.5 s for it once start-up no longer read it here. Plain Python
    parsing lets the GUI thread run in between. It holds
    ``background_threads.FIRST_IMPORTS``, so the warm-ups and a run's
    first import of the engine never import at the same time (SRelD K-44)."""

    def run(self) -> None:
        with FIRST_IMPORTS:
            from ..engine import spaceweather

            try:
                spaceweather.real_data_path("bundled")  # load_celestrak keeps what it parsed
            except Exception:  # noqa: BLE001 -- a missing file is reported where it is used
                _logger.debug("space-weather warm-up failed", exc_info=True)

    def stop(self) -> None:
        """It ends by itself in under a second."""


class _FigureWarmUp(QThread):
    """Builds one small figure (``results_widget.warm_up_figures``): plotly
    loads its figure classes and validators on first use, which held the
    first run's end 0.3 s on the GUI thread. Plain Python, as above, and
    with ``FIRST_IMPORTS`` held, as above."""

    def run(self) -> None:
        with FIRST_IMPORTS:
            from .results_widget import warm_up_figures

            try:
                warm_up_figures()
            except Exception:  # noqa: BLE001 -- the first plot then loads them itself, as before
                _logger.debug("figure warm-up failed", exc_info=True)

    def stop(self) -> None:
        """It ends by itself in about 0.1 s."""


class _BasiliskWarmUp(QThread):
    """Loads the part of Basilisk that converts an orbit (decision RESP-7):
    the Orbit area, shown first, held the window 0.35 s for it on the GUI
    thread. In a worker, as a run's own first import of it, and with
    ``FIRST_IMPORTS`` held, as above."""

    def run(self) -> None:
        with FIRST_IMPORTS:
            try:
                from ..engine.orbit_conversion import central_body_mu

                central_body_mu("earth")
            except Exception:  # noqa: BLE001 -- without Basilisk: said where an orbit is converted
                _logger.debug("Basilisk warm-up failed", exc_info=True)

    def stop(self) -> None:
        """It ends by itself in under a second."""


class _InventoryWorker(QThread):
    """Waits for the reference data inventory read in a child process
    (:mod:`gui.reference_data_process`, UI overhaul M9): on the GUI thread
    it took 1.5 s of start-up, and on a worker thread it still held the
    interpreter for most of that."""

    done = Signal(object, object)  # the inventory (reference_data files), the Basilisk version
    failed = Signal(str)  # why the read failed (audit G10); neither is sent when the window stops it

    def stop(self) -> None:
        self.reader.stop()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        from .reference_data_process import InventoryReader

        self.reader = InventoryReader()

    def run(self) -> None:
        from .reference_data_process import InventoryReadError

        try:
            read = self.reader.read()
        except InventoryReadError as exc:
            _logger.warning("Could not read the reference data files: %s", exc)
            self.failed.emit(str(exc))
            return
        if read is not None:
            self.done.emit(*read)


class _TaskWorker(QThread):
    """Runs one download, import or rollback off the GUI thread."""

    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, task: Callable[[], object], parent=None):
        super().__init__(parent)
        self._task = task

    def run(self) -> None:
        try:
            self._task()
        except Exception as exc:  # noqa: BLE001 -- report any failure, never crash the worker silently
            _logger.exception("Data task failed")
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit()


def _fetch_support_data():
    from ..engine import kernels

    failed = [s for s in kernels.ensure_kernels() if not s.available]
    if failed:
        raise RuntimeError("; ".join(f"{s.filename}: {s.error}" for s in failed))


def _fetch_space_weather():
    from ..engine import spaceweather

    spaceweather.fetch("SW-All", force=True)


def _fetch_earth_orientation():
    from ..engine import earth_orientation

    earth_orientation.fetch()


def _fetch_small_bodies():
    from ..engine import small_bodies

    for body in small_bodies.BODIES.values():
        small_bodies.fetch(body.name)
        small_bodies.fetch_shape(body)


def _fetch_planetary_ephemeris():
    from ..engine import ephemerides

    for ephemeris in ephemerides.DOWNLOADABLE.values():
        ephemerides.fetch(ephemeris.name)


def _fetch_itu_p676():
    from ..engine import gaseous_attenuation

    gaseous_attenuation.fetch()


def _fetch_ae8():
    from ..engine import radiation_belts

    radiation_belts.fetch()


_DOWNLOAD_TASKS: dict[str, Callable[[], object]] = {
    "support_data": _fetch_support_data,
    "space_weather": _fetch_space_weather,
    "earth_orientation": _fetch_earth_orientation,
    "small_bodies": _fetch_small_bodies,
    "planetary_ephemeris": _fetch_planetary_ephemeris,
    "itu_p676": _fetch_itu_p676,
    "ae8": _fetch_ae8,
}


def changes(before: list[reference_data.ReferenceFile], after: list[reference_data.ReferenceFile]) -> list[str]:
    """Short lines on what a download, import or rollback changed."""
    old = {(f.kind, f.name): f for f in before}
    lines = []
    for file in after:
        previous = old.pop((file.kind, file.name), None)
        if previous is None:
            lines.append(f"{file.name}: new ({file.covers or file.status})")
        elif (previous.sha256, previous.covers, previous.status) != (file.sha256, file.covers, file.status):
            detail = f"now {file.covers}" if file.covers and file.covers != previous.covers else "replaced"
            if previous.status != file.status:
                detail += f", {previous.status} -> {file.status}"
            lines.append(f"{file.name}: {detail}" + (f" (was {previous.covers})"
                                                     if previous.covers and previous.covers != file.covers else ""))
    lines += [f"{name}: removed" for (_kind, name) in old]
    return lines or ["Nothing changed: the files were already the newest available."]


class DataPanelWidget(QWidget):
    """Reference data files, with consented downloads, import and rollback."""

    refreshed = Signal()  # after every refresh(): the status bar re-reads its summary
    read_failed = Signal(str)  # a background read failed (audit G10): the status bar says so

    def __init__(self, parent: QWidget | None = None, load: bool = True):
        super().__init__(parent)
        self.files: list = []  # the last inventory shown
        self._wanted = ""  # the provenance key of the file to select once the inventory is shown (select_file)
        self.basilisk_version: object = NOT_READ  # as the child read it with the files; NOT_READ: ask
        self._reader: _InventoryWorker | None = None
        layout = QVBoxLayout(self)
        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.retry_button = QPushButton("Retry")
        self.retry_button.setToolTip("Reads the files on this computer again, in the background. No network.")
        self.retry_button.clicked.connect(self.retry_read)
        self.retry_button.hide()  # shown when a read fails
        status_row = QHBoxLayout()
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(status_row)
        # Model/view, no grid lines; Ctrl+C copies the rows (UI-49). Long URLs keep both ends (elided in the middle).
        self.table = DataTable("Reading the reference data files...")
        self.table.set_fit_width()  # the columns share the window's width (UI-49, B9)
        layout.addWidget(self.table)

        row = QHBoxLayout()
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.setToolTip("Reads the files on this computer again. No network.")
        self.refresh_button.clicked.connect(self.refresh)
        row.addWidget(self.refresh_button)
        self.download_button = self._menu_button(
            "Download...", "Asks before downloading, naming the source, the files and their size.",
            [(d.title, lambda checked=False, key=d.key: self.download(key))
             for d in reference_data.DOWNLOADS.values()])
        self.import_button = self._menu_button(
            "Import file...", "Install a file you already have, for example from removable media. No network.",
            [("Space-weather file (CelesTrak CSV or TXT)...", self.import_space_weather),
             ("Earth orientation files (NAIF Earth PCKs)...", self.import_earth_orientation),
             ("433 Eros ephemeris (eros_1900_2100.bsp)...", self.import_small_body),
             ("Planetary ephemeris DE440 (de440.bsp)...", self.import_planetary_ephemeris),
             ("ITU-R P.676-13 Part 1 (R-REC-P.676-13-Part1.txt)...", self.import_itu_p676),
             ("Trapped electron maps (ae8min.asc and ae8max.asc)...", self.import_ae8)])
        self.rollback_button = self._menu_button(
            "Roll back...", "Put back the version that the last download or import replaced.",
            [("Space weather", lambda: self.roll_back("space_weather")),
             ("Earth orientation", lambda: self.roll_back("earth_orientation"))])
        for button in (self.download_button, self.import_button, self.rollback_button):
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        self._worker: _TaskWorker | None = None
        self.last_changes: list[str] = []
        self.apply_network_policy()
        if load:
            self.refresh()
        else:
            self.status_label.setText("Reading the reference data files...")

    def _menu_button(self, text: str, tooltip: str, items) -> QToolButton:
        button = QToolButton()
        button.setProperty("tertiary", True)  # styled as a secondary button (theme/qss.py)
        button.setText(text)
        button.setToolTip(tooltip)
        button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(button)
        for label, slot in items:
            menu.addAction(label).triggered.connect(slot)
        button.setMenu(menu)
        return button

    # -- table ------------------------------------------------------------

    def refresh(self) -> None:
        """Re-read the local files (no network)."""
        self.show_files(reference_data.inventory())

    def _on_read(self, files: list, basilisk_version) -> None:
        self.show_files(files, basilisk_version)

    def refresh_in_background(self, start_up: bool = False) -> None:
        """Re-read the local files in a child process; the table (and the
        status bar, through ``refreshed``) follows when it is done. At
        ``start_up``, a window after this process's first one shows the
        first one's read."""
        global _start_up_read
        if start_up and _start_up_read is not None:
            self._on_read(*_start_up_read)
            return
        if self._reader is not None and self._reader.isRunning():
            return
        # Not the panel's child: a panel deleted mid-read must not destroy
        # a running thread (Qt aborts the process); kept until it ends.
        reader = _InventoryWorker()
        if start_up:
            reader.done.connect(_remember_start_up_read)
        reader.done.connect(self._on_read)
        reader.failed.connect(self._on_read_failed)
        self._reader = reader
        _start(reader)

    def retry_read(self) -> None:
        """Retry: read the files again after a failed read."""
        self.retry_button.hide()
        self.status_label.setText("Reading the reference data files...")
        self.refresh_in_background()

    def _on_read_failed(self, message: str) -> None:
        """The read failed: say so, with Retry (audit G10)."""
        self.status_label.setText(f"Could not read the reference data files: {message}")
        self.retry_button.show()
        self.read_failed.emit(message)

    def read_at_start_up(self) -> None:
        """The window's first read of the files (:meth:`refresh_in_background`)."""
        self.refresh_in_background(start_up=True)

    def wait_for_reader(self) -> None:
        """End a background read (closing the window): it only reads files."""
        if self._reader is not None:
            self._reader.stop()
            self._reader.wait()

    def show_files(self, files: list, basilisk_version: object = None) -> None:
        """Show ``files``, an inventory of the reference data files (and
        keep the Basilisk version read with them, for the status bar)."""
        self.files = files
        self.basilisk_version = NOT_READ if basilisk_version is None else basilisk_version
        self.retry_button.hide()
        self._files = files
        status, covers = _COLUMNS.index("Status"), _COLUMNS.index("Covers")
        rows = []
        for file in files:
            values = [kind_text(file.kind), file.name, status_text(file.status), file.covers or _NO_DATES,
                      file.sha256[:12] + ("…" if file.sha256 else ""), file.installed_utc[:10], file.source]
            mark = STATUS_SHOWN.get(file.status)
            rows.append(Row(values, tooltips={
                _COLUMNS.index("File"): file.path or file.note,
                status: file.note,
                covers: file.covers or "No dates: the data do not change with time",
                _COLUMNS.index("SHA-256"): file.sha256 or "not computed (the file could not be read)",
                _COLUMNS.index("Source"): file.source},
                marks={status: mark[1:]} if mark is not None else {}))
        self.table.set_table(_COLUMNS, rows, stretch=_COLUMNS.index("Source"),
                             code=(_COLUMNS.index("SHA-256"),))
        self.table.set_hidden_columns([covers] if not any(f.covers for f in files) else [])
        if self._wanted and self._select(self._wanted):
            self._wanted = ""
        problems = [f for f in files if reference_data.needs_attention(f)]
        optional = [f for f in files if f.status == reference_data.NOT_DOWNLOADED]
        self.status_label.setText(
            f"{len(files)} reference data file(s); " + (
                f"{len(problems)} need attention: " + ", ".join(f"{f.name} ({status_text(f.status).lower()})"
                                                                for f in problems)
                if problems else "all present and current" if not optional else "the others present and current")
            + (f"; {len(optional)} optional file(s) not downloaded (Download... gets them when needed)."
               if optional else "."))
        self.refreshed.emit()

    def select_file(self, key: str) -> bool:
        """Select the row of the file of the provenance key ``key`` (a
        trace's data file, slice TR-R1a-12): now when the inventory has it,
        else when the next read shows it. False when it is not shown now."""
        self._wanted = key
        if self._select(key):
            self._wanted = ""
            return True
        return False

    def _select(self, key: str) -> bool:
        row = reference_data.file_of_key(self.files, key)
        if row is None:
            return False
        index = self.table.proxy.mapFromSource(self.table.model.index(row, 0))
        if not index.isValid():
            return False
        self.table.view.selectRow(index.row())
        self.table.view.scrollTo(index)
        self.table.view.setFocus()
        return True

    # -- actions ----------------------------------------------------------

    def confirm_download(self, download: reference_data.Download) -> bool:
        """The consent prompt: what, from where, how much. Default No."""
        text = (f"{download.title}\n\nFrom: {download.source}\nFiles: {', '.join(download.files)}\n"
                f"Size: {download.approx_size}\n"
                + (f"Licence: {download.licence}\n" if download.licence else "")
                + "\nThe previous files are kept where the data can be rolled back. Nothing else is sent or received.")
        answer = QMessageBox.question(self, "Download reference data?", text,
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
        return answer == QMessageBox.StandardButton.Yes

    def download(self, key: str) -> bool:
        """Download after consent; False when declined or busy."""
        download = reference_data.DOWNLOADS[key]
        if self._busy() or not self.confirm_download(download):
            return False
        self._start(_DOWNLOAD_TASKS[key], f"Downloading: {download.title}...")
        return True

    def import_space_weather(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import space-weather file", "", "CelesTrak (*.csv *.txt)")
        if path and not self._busy():
            from ..engine import spaceweather

            self._start(lambda: spaceweather.import_file(path), "Importing the space-weather file...")

    def import_earth_orientation(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Import Earth orientation files", "",
                                                "NAIF Earth PCK (*.bpc *.cmt)")
        if paths and not self._busy():
            from ..engine import earth_orientation

            self._start(lambda: earth_orientation.import_files(paths), "Importing the Earth orientation files...")

    def import_small_body(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import the 433 Eros ephemeris", "",
                                              "NAIF SPK kernel (*.bsp)")
        if path and not self._busy():
            from ..engine import small_bodies

            self._start(lambda: small_bodies.import_file(path), "Importing the 433 Eros ephemeris...")

    def import_planetary_ephemeris(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import the planetary ephemeris DE440", "",
                                              "NAIF SPK kernel (*.bsp)")
        if path and not self._busy():
            from ..engine import ephemerides

            self._start(lambda: ephemerides.import_file(path), "Importing the planetary ephemeris DE440...")

    def import_itu_p676(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import ITU-R P.676-13 Part 1", "", "Text (*.txt)")
        if path and not self._busy():
            from ..engine import gaseous_attenuation

            self._start(lambda: gaseous_attenuation.import_file(path), "Importing ITU-R P.676-13 Part 1...")

    def import_ae8(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "Import AE8 MIN and AE8 MAX", "", "AE8 maps (*.asc)")
        if paths and not self._busy():
            from ..engine import radiation_belts

            self._start(lambda: radiation_belts.import_files(paths), "Importing the trapped electron maps...")

    def roll_back(self, which: str) -> None:
        if self._busy():
            return
        if which == "space_weather":
            from ..engine import spaceweather

            task = spaceweather.rollback
        else:
            from ..engine import earth_orientation

            task = earth_orientation.rollback
        self._start(task, "Rolling back...")

    def _busy(self) -> bool:
        return self._worker is not None and self._worker.isRunning()

    def _start(self, task: Callable[[], object], message: str) -> None:
        self._before = reference_data.inventory()
        for button in (self.download_button, self.import_button, self.rollback_button, self.refresh_button):
            button.setEnabled(False)
        self.status_label.setText(message)
        self._worker = _TaskWorker(task)  # no parent (K-44, background_threads.start_detached)
        self._worker.finished_ok.connect(self._on_finished)
        self._worker.failed.connect(self._on_failed)
        start_detached(self._worker)

    def _enable(self) -> None:
        for button in (self.download_button, self.import_button, self.rollback_button, self.refresh_button):
            button.setEnabled(True)
        self.apply_network_policy()

    def apply_network_policy(self) -> None:
        """Offline (``network.policy``), Download is off and says why; Import
        installs files from disk as before."""
        current = network.policy()
        if self._worker is None or not self._worker.isRunning():
            self.download_button.setEnabled(not current.offline)
        self.download_button.setToolTip(current.describe() if current.offline else
                                        "Asks before downloading, naming the source, the files and their size.")

    def _on_finished(self) -> None:
        self._enable()
        self.refresh()
        self.last_changes = changes(self._before, self._files)
        self.status_label.setText("Done. " + " ".join(self.last_changes))

    def _on_failed(self, message: str) -> None:
        self._enable()
        self.refresh()
        self.last_changes = []
        self.status_label.setText(f"Failed: {message}. The previous files are unchanged.")

    def wait_for_worker(self, timeout_ms: int = 60000) -> None:  # [ms]
        if self._worker is not None:
            self._worker.wait(timeout_ms)
