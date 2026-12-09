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

"""Run › Pipeline (slice TR-R2-13, design section R2, decision TR-100):
the modules of the last run's simulation in execution order, as a
``DataTable``.

The page shows the record of ``pipeline.json`` (``engine.pipeline_export``,
decision TR-97) that the run worker made (``ResultSet.pipeline``): the
command ``spacemissionstudio pipeline``, the file and this page show one
record. The page only turns the record into rows; it builds and runs
nothing, so it does no heavy work on the GUI thread.

One row per module:

=============  ======================================================
Column         From the record's module
=============  ======================================================
#              ``index``, the execution index (the first sort)
Spacecraft     ``engine.pipeline_export.owner_text``: the spacecraft,
               ``shared`` or ``-``
Class          ``class`` (``-`` when it is not known)
Tag            ``tag``, the Basilisk model tag
Task           ``task``
Rate [Hz]      ``rate_hz`` (``-`` when the record has none)
Priority       ``priority``, the module's priority in its task
=============  ======================================================

A header click sorts by a column (numbers by value). The filter keeps the
modules whose spacecraft, class, tag or task contains its text (case does
not matter), after a pause in typing. Before a run, and after a run that
kept no record, the page shows its empty state with **Run**.

:func:`module_rows` gives the rows without Qt, for tests and text.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QVBoxLayout, QWidget

from ..engine import pipeline_export
from .data_table import DataTable, Row
from .theme import SPACE
from .widgets import EmptyState, set_off_reason

HEADERS = ("#", "Spacecraft", "Class", "Tag", "Task", "Rate [Hz]", "Priority")
ORDER, SPACECRAFT, CLASS, TAG, TASK, RATE, PRIORITY = range(len(HEADERS))
_NUMERIC = (ORDER, RATE, PRIORITY)
_CODE = (CLASS, TAG)  # identifiers: the monospace font
_FILTERED = (SPACECRAFT, CLASS, TAG, TASK)  # the columns the filter reads
NO_RECORD = "No pipeline yet: run the scenario to list its modules."  # why the filter and Copy are off (UI-42)
FILTER_DELAY_MS = 250  # [ms] the pause in typing before the filter applies (CLAUDE.md, design rule 6)


def _rate_text(rate_hz) -> str:
    return "-" if rate_hz is None else f"{rate_hz:g}"  # as the text table of the pipeline command


def module_rows(record: dict | None) -> list[tuple[str, ...]]:
    """The texts of the page's rows (:data:`HEADERS`), one per module of
    the ``pipeline.json`` record ``record``, in execution order. Empty for
    no record (``{}`` or None)."""
    if not record:
        return []
    return [(str(module["index"]), pipeline_export.owner_text(module), module["class"] or "-", module["tag"],
             module["task"], _rate_text(module["rate_hz"]), str(module["priority"]))
            for module in record.get("modules", ())]


def _sort_keys(module: dict, cells: tuple[str, ...]) -> tuple:
    """The values a header click sorts by: numbers by value, texts as shown."""
    rate = module["rate_hz"]
    return (module["index"], cells[SPACECRAFT], cells[CLASS], cells[TAG], cells[TASK],
            -1.0 if rate is None else float(rate), module["priority"])


class PipelineView(QWidget):
    """Run › Pipeline (see the module docstring). ``run_requested``: the
    empty state's Run."""

    run_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.record: dict = {}
        self._haystacks: list[str] = []  # per model row: the filtered columns, lower case
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["sm"])
        bar = QHBoxLayout()
        bar.setSpacing(SPACE["sm"])
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter: a spacecraft, class, tag or task")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setAccessibleName("Filter the modules")
        self.filter_edit.textChanged.connect(self._on_filter_typed)
        bar.addWidget(self.filter_edit, 1)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the selected modules, or all modules shown, as tab-separated text (Ctrl+C)")
        bar.addWidget(self.copy_button)
        layout.addLayout(bar)

        # The one empty state (UI audit UI-15); its Run is secondary, the top bar's Run is the accent (UI-03).
        self.empty = EmptyState("No pipeline yet", "Run the scenario. Its modules are listed here in execution order, "
                                "with their spacecraft, class, tag, task, rate and priority.", "Run")
        self.empty_run_button = self.empty.button
        self.empty_run_button.clicked.connect(self.run_requested)
        layout.addWidget(self.empty, 1)

        self.table = DataTable("No module matches the filter.")
        self.table.set_sortable(ORDER)
        self.copy_button.clicked.connect(self.table.copy)
        layout.addWidget(self.table, 1)

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(FILTER_DELAY_MS)
        self._filter_timer.timeout.connect(self.apply_filter)
        self.set_record(None)

    def set_record(self, record: dict | None) -> None:
        """Show the modules of the ``pipeline.json`` record ``record``
        (``ResultSet.pipeline``); None or ``{}``: the empty state."""
        self.record = record or {}
        modules = list(self.record.get("modules", ()))
        texts = module_rows(self.record)
        # The class's Python module on hover (the record's class_module), when it is known.
        rows = [Row(cells, keys=_sort_keys(module, cells),
                    tooltips={CLASS: module["class_module"]} if module.get("class_module") else {})
                for module, cells in zip(modules, texts, strict=True)]
        self._haystacks = ["\n".join(cells[c] for c in _FILTERED).lower() for cells in texts]
        if rows:
            self.table.set_table(HEADERS, rows, numeric=_NUMERIC, stretch=TAG, code=_CODE)
            self.table.sort_by(ORDER)
        else:
            self.table.clear()
        shown = bool(rows)
        self.table.setVisible(shown)
        self.empty.setVisible(not shown)
        set_off_reason(self.filter_edit, shown, NO_RECORD)
        set_off_reason(self.copy_button, shown, NO_RECORD)
        self.apply_filter()

    def _on_filter_typed(self, _text: str) -> None:
        self._filter_timer.start()  # applied after a pause in typing

    def apply_filter(self) -> None:
        """Keep the modules whose spacecraft, class, tag or task contains
        the filter's text; say so when none does."""
        self._filter_timer.stop()
        needle = self.filter_edit.text().strip().lower()
        if not self._haystacks:
            return
        haystacks = self._haystacks
        self.table.set_row_filter(None if not needle else lambda row: needle in haystacks[row])
        self.table.stack.setCurrentWidget(self.table.view if self.table.row_count() else self.table.empty)
