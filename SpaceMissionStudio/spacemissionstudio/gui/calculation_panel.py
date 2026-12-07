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
"""The Calculation panel (transparency plan, Phase 4b; the plan's "Explain drawer"): how a computed number
was reached, one click from the number.

A page with computed numbers (the Budget, End of Life, the mission
dashboard's link) emits ``calculation_requested`` with an :class:`Explanation`:
the trace of the number asked about, and the traces of the numbers it is
built from (``engine.trace``). The main window shows it in the Calculation
panel, a dock beside the Inspector that is hidden until asked for. (Explain,
Scenario › Overview, says what a scenario does; this says how a number was
computed.)

The panel shows, from the top (design ``docs/developer/transparency-design.md``
section 5.4; slices TR-R1a-11 to TR-R1a-13, decisions TR-21, TR-22 and
TR-24):

- the header: the quantity, its value and unit, and a value sheet with the
  kind of the number, the selectable model in effect and the code that
  computed it;
- the equation: its catalogue entry (``engine.equations``), the equation and
  its reference, and **Open model page** (``model_page_requested``: the
  window opens Help at the page's anchor);
- the inputs and the intermediates, each a value sheet (name and symbol,
  value, unit) with the source of each value on a line under it, so that
  the 320 px dock shows it without a sideways scroll;
- the data files the number used, for a series or one of its samples the
  series' lineage (``engine.lineage``), and the notes.

An input that is another number of the same explanation (source
``trace: ...``) has **Open** to that number's trace; **Back** returns. An
input whose source names a scenario field, a parameter, a constant or a
series, and each data file, has **Go to**: the panel emits
``source_requested(Ref)`` and the window opens what it names (slice
TR-R1a-12). **Copy** puts the text on the clipboard, as ``--explain``
prints it; **Copy JSON** the trace record; **Export...** writes the same
record to a ``.json`` file, in a worker (slice TR-R1a-13).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import json
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from ..engine import equations
from ..engine.reference_data import data_file_kind
from ..engine.trace import Quantity, Ref, Trace
from .feedback import report
from .theme import SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import EmptyState

#: The ref kinds the window can open (``MainWindow.open_source``); a trace opens in the panel itself.
NAVIGABLE = ("field", "parameter", "constant", "series", "data_file")

#: How a tooltip names each kind of ref.
_REF_TEXT = {"field": "scenario field", "parameter": "parameter", "constant": "constant", "series": "series",
             "data_file": "reference data file"}

#: What each kind of trace (``engine.trace.TRACE_KINDS``) is, as the header says it.
KIND_TEXT = {"analysis": "analysis figure", "input": "input value", "series": "series of the run",
             "sample": "sample of a series"}


@dataclass
class Explanation:
    """The number asked about (``traces[0]``) and the ones it is built from."""

    title: str  # where it was asked from, e.g. "Budget: sat-1"
    traces: list[Trace] = field(default_factory=list)
    lineage: object = None  # engine.lineage.SeriesLineage of the series the number belongs to, if any

    def find(self, quantity: str) -> Trace | None:
        """The trace of ``quantity`` (or with that id)."""
        return next((trace for trace in self.traces if quantity in (trace.quantity, trace.id) and quantity), None)

    def starting_with(self, trace: Trace | None) -> Explanation | None:
        """The same explanation with ``trace`` first (a number of a page
        asked about; the others are reached from it); None for no trace."""
        if trace is None:
            return None
        return Explanation(self.title, [trace] + [other for other in self.traces if other is not trace], self.lineage)


def lineage_rows(lineage) -> list[tuple[str, str, str]]:
    """The lineage as value-sheet rows (name, value, unit), the empty ones left out."""
    if lineage is None:
        return []
    refs = ", ".join(ref.name for ref in lineage.configured_by)
    rows = [("Made by", {"basilisk_message": "a Basilisk message, recorded", "python_post": "computed after the run",
                         "sms_module": "a SpaceMissionStudio module, logged"}.get(lineage.producer, lineage.producer), ""),
            ("Module", lineage.module_class, ""), ("Tag", lineage.model_tag, ""),
            ("Message", f"{lineage.message}.{lineage.field}" if lineage.message else "", ""),
            ("Task", lineage.task, ""),
            ("Priority", "" if lineage.priority is None else str(lineage.priority), ""),
            ("Task period", "" if lineage.task_period_s is None else f"{lineage.task_period_s:g}", "s"),
            ("Recorded every", "" if lineage.recorder_interval_s is None else (
                "task step" if lineage.recorder_interval_s == 0 else f"{lineage.recorder_interval_s:g}"),
             "" if not lineage.recorder_interval_s else "s"),
            ("Frame", lineage.frame, ""), ("Derived from", ", ".join(lineage.derived_from), ""),
            ("Function", lineage.function, ""), ("Configured by", refs, ""), ("Model page", lineage.docs, ""),
            ("Note", lineage.note, "")]
    return [row for row in rows if row[1]]


def header_rows(trace: Trace) -> list[tuple[str, str, str]]:
    """The header's value-sheet rows: the kind, the model in effect and the
    code that computed the number (the empty ones left out)."""
    rows = [("Kind", KIND_TEXT.get(trace.kind, trace.kind), "")]
    if trace.model is not None:
        rows.append(("Model", f"{trace.model.name} = {trace.model.choice}"
                     + (f" (plugin {trace.model.plugin})" if trace.model.plugin else ""), ""))
    if trace.code is not None and trace.code.module:
        rows.append(("Computed by", f"{trace.code.module}.{trace.code.function}"
                     + (f" (version {trace.code.version})" if trace.code.version else ""), ""))
    return rows


def quantity_row(quantity: Quantity) -> tuple[str, str, str]:
    """An input or intermediate as a value-sheet row: its name with its
    symbol, its value, and its unit without the brackets ("[m/s]" is "m/s",
    "[-]" none)."""
    unit = quantity.unit.strip()
    if unit.startswith("[") and unit.endswith("]"):
        unit = unit[1:-1]
    name = f"{quantity.name} ({quantity.symbol})" if quantity.symbol else quantity.name
    return name, value_text(quantity.value), "" if unit == "-" else unit


def value_text(value) -> str:
    """A trace value as the panel and the Inspector show it."""
    if value is None:
        return "-"
    return f"{value:.10g}" if isinstance(value, float) else str(value)


class _ExportWorker(QThread):
    """A trace record written to a ``.json`` file off the GUI thread."""

    finished_ok = Signal(str)  # the path written
    failed = Signal(str)

    def __init__(self, path: Path, record: dict, parent=None) -> None:
        super().__init__(parent)
        self._path, self._record = Path(path), record

    def run(self) -> None:
        try:
            self._path.write_text(json.dumps(self._record, indent=2, default=str) + "\n", encoding="utf-8")
        except (OSError, TypeError, ValueError) as exc:
            self.failed.emit(str(exc))
            return
        self.finished_ok.emit(str(self._path))


_EXPORTS: set = set()  # the export threads running, kept until each ends


def _label(text: str = "", tone: str | None = None, role: str | None = None, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setWordWrap(wrap)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if tone is not None or role is not None:
        set_role(label, role=role, tone=tone)
    return label


class CalculationPanel(QWidget):
    """See this module's docstring. ``source_requested(Ref)``: **Go to**
    on an input whose source names a field, a parameter, a constant or a
    series, or on a data file.
    ``model_page_requested(str)``: **Open model page**, with the catalogue
    entry's ``docs`` ("docs/models/<page>.md#<anchor>")."""

    source_requested = Signal(object)
    model_page_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._explanation: Explanation | None = None
        self._history: list[Trace] = []
        self._export_worker: _ExportWorker | None = None
        self.source_labels: list[QLabel] = []  # per input and intermediate with a source: where it came from
        self.open_buttons: dict[str, QPushButton] = {}  # by the trace each opens
        self.go_buttons: list[QPushButton] = []  # per input whose source the window can open
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["sm"], SPACE["md"], SPACE["sm"], SPACE["md"])  # the dock is 320 px wide
        layout.setSpacing(SPACE["sm"])
        self.empty_label = EmptyState("No calculation shown", "Choose Show calculation beside a computed number to "
                                      "see how it was computed: the equation, each input with its unit and source, "
                                      "and the standard it comes from.", compact=True)
        layout.addWidget(self.empty_label)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(SPACE["sm"])
        # Where it was asked from, and Back to the number this one was opened from.
        top = QHBoxLayout()
        self.back_button = set_role(QPushButton("Back"), variant="ghost")
        self.back_button.setToolTip("The number this one was opened from")
        self.back_button.clicked.connect(self.back)
        top.addWidget(self.back_button)
        self.context_label = _label(tone="secondary")
        top.addWidget(self.context_label, 1)
        body.addLayout(top)
        self.scroll = scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        # The header: the number, and what kind of number it is.
        self.result_label = _label(role="strong")
        column.addWidget(self.result_label)
        self.header_sheet = ValueSheet(wrap=True)
        column.addWidget(self.header_sheet)
        # The equation: the catalogue's entry, the equation, its reference and the model page.
        self.equation_title_label = _label(role="heading")
        column.addWidget(self.equation_title_label)
        self.equation_label = _label(role="mono")
        column.addWidget(self.equation_label)
        self.general_label = _label(role="mono", tone="secondary")
        column.addWidget(self.general_label)
        self.reference_label = _label(tone="secondary")
        column.addWidget(self.reference_label)
        self.model_page_button = set_role(QPushButton("Open model page"), variant="ghost")
        self.model_page_button.clicked.connect(self.open_model_page)
        column.addWidget(self.model_page_button, 0, Qt.AlignmentFlag.AlignLeft)
        # What it was computed from.
        self.inputs_sheet = ValueSheet("Inputs")
        column.addWidget(self.inputs_sheet)
        self.intermediates_sheet = ValueSheet("Intermediates")
        column.addWidget(self.intermediates_sheet)
        self.data_files_sheet = ValueSheet("Data files", wrap=True)
        column.addWidget(self.data_files_sheet)
        self.lineage_sheet = ValueSheet("How the series was made", wrap=True)
        column.addWidget(self.lineage_sheet)
        self.notes_list = NoteList("note")
        column.addWidget(self.notes_list)
        column.addStretch(1)
        scroll.setWidget(content)
        body.addWidget(scroll, 1)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy this explanation as text, as --explain prints it")
        self.copy_button.clicked.connect(self.copy)
        buttons.addWidget(self.copy_button)
        self.copy_json_button = QPushButton("Copy JSON")
        self.copy_json_button.setToolTip("Copy this trace as its JSON record (trace record version 2)")
        self.copy_json_button.clicked.connect(self.copy_json)
        buttons.addWidget(self.copy_json_button)
        self.export_button = QPushButton("Export...")
        self.export_button.setToolTip("Save this trace as a JSON file: its record, with the series' lineage")
        self.export_button.clicked.connect(self.on_export)
        buttons.addWidget(self.export_button)
        body.addLayout(buttons)
        layout.addWidget(self.body, 1)
        self.body.setVisible(False)

    # -- what it shows ------------------------------------------------------------------------
    def explain(self, explanation: Explanation) -> None:
        """Show ``explanation``'s first trace; its others are reached from it."""
        self._explanation = explanation
        self._history = []
        if explanation.traces:
            self._show(explanation.traces[0])
        else:
            self.clear()

    def clear(self) -> None:
        self._explanation, self._history = None, []
        self.empty_label.setVisible(True)
        self.body.setVisible(False)

    @property
    def explanation(self) -> Explanation | None:
        """The explanation shown."""
        return self._explanation

    @property
    def trace(self) -> Trace | None:
        """The trace shown."""
        return self._history[-1] if self._history else None

    def open(self, quantity: str) -> bool:
        """Show the explanation's trace of ``quantity``; False when it has none."""
        trace = self._explanation.find(quantity) if self._explanation is not None else None
        if trace is None:
            return False
        self._show(trace)
        return True

    def back(self) -> None:
        if len(self._history) > 1:
            self._history.pop()
            self._render(self._history[-1])

    def copy(self) -> None:
        if self.trace is not None:
            QApplication.clipboard().setText("\n".join(self.trace.text()))

    def copy_json(self) -> None:
        """The trace's record, with the series' lineage when there is one."""
        if self.trace is not None:
            QApplication.clipboard().setText(json.dumps(self.record(), indent=2, default=str))

    def record(self) -> dict | None:
        """The trace shown as its record (``Trace.to_dict``), with the
        series' lineage when there is one; None when none is shown."""
        if self.trace is None:
            return None
        record = self.trace.to_dict()
        if self._explanation is not None and self._explanation.lineage is not None:
            record["lineage"] = self._explanation.lineage.to_dict()
        return record

    def on_export(self) -> None:
        """Export...: ask for the file, then :meth:`export_json`."""
        if self.trace is None:
            return
        name = "".join(c if c.isalnum() or c in "-_" else "_" for c in self.trace.quantity.lower()).strip("_")
        path, _filter = QFileDialog.getSaveFileName(self, "Export the trace as JSON", f"trace_{name or 'number'}.json",
                                                    "JSON (*.json)")
        if path:
            self.export_json(Path(path))

    def export_json(self, path: Path) -> bool:
        """Write :meth:`record` to ``path`` in a worker; a toast says when
        it is written. False when there is no trace or an export goes."""
        record = self.record()
        if record is None or self._export_worker is not None:
            return False
        worker = self._export_worker = _ExportWorker(path, record)
        worker.finished_ok.connect(self._on_exported)
        worker.failed.connect(self._on_export_failed)
        _EXPORTS.add(worker)
        worker.finished.connect(lambda: _EXPORTS.discard(worker))
        self.export_button.setEnabled(False)
        worker.start()
        return True

    def wait_for_export(self, timeout_ms: int = 30000) -> None:  # [ms]
        """Wait for an export that goes (for tests)."""
        worker = self._export_worker
        if worker is not None:
            worker.wait(timeout_ms)
            QApplication.processEvents()

    def _end_export(self) -> None:
        worker, self._export_worker = self._export_worker, None
        if worker is not None:
            worker.wait()
        self.export_button.setEnabled(True)

    def _on_exported(self, path: str) -> None:
        self._end_export()
        report(self, f"Exported the trace to {path}", kind="success")

    def _on_export_failed(self, message: str) -> None:
        self._end_export()
        report(self, f"Could not export the trace: {message}")

    def open_model_page(self) -> None:
        """Open model page: the catalogue entry's page, at its anchor."""
        entry = equations.equation(self.trace.equation_id) if self.trace is not None else None
        if entry is not None:
            self.model_page_requested.emit(entry.docs)

    def _show(self, trace: Trace) -> None:
        self._history.append(trace)
        self._render(trace)

    def _render(self, trace: Trace) -> None:
        self.empty_label.setVisible(False)
        self.body.setVisible(True)
        self.context_label.setText(self._explanation.title if self._explanation is not None else "")
        self.result_label.setText(f"{trace.quantity}: {trace.symbol} = {value_text(trace.value)} {trace.unit}")
        self.header_sheet.set_rows(header_rows(trace))
        entry = equations.equation(trace.equation_id)
        self.equation_title_label.setText(f"Equation: {entry.title} ({entry.id})" if entry is not None
                                          else "Equation")
        self.equation_label.setText(trace.equation)
        general = entry is not None and entry.text and entry.text != trace.equation
        self.general_label.setText(f"General form: {entry.text}" if general else "")
        self.general_label.setVisible(bool(general))
        self.reference_label.setText(f"From: {trace.reference}")
        self.model_page_button.setVisible(entry is not None)
        if entry is not None:
            page, _, anchor = entry.docs.partition("#")
            self.model_page_button.setToolTip(f"Open the model page {page.rsplit('/', 1)[-1].removesuffix('.md')} "
                                              f"in Help, at its section {anchor}")
            self.model_page_button.setAccessibleName("Open model page")
        self.source_labels, self.open_buttons, self.go_buttons = [], {}, []
        for sheet, quantities in ((self.inputs_sheet, trace.inputs), (self.intermediates_sheet, trace.intermediates)):
            sheet.set_rows([quantity_row(q) for q in quantities],
                           sources=[q.source or "(source not recorded)" for q in quantities],
                           actions=[self._link(q) for q in quantities])
            sheet.setVisible(bool(quantities))
            self.source_labels += sheet.source_labels
        self.data_files_sheet.set_rows([(key, data_file_kind(key), "") for key in trace.data_files],
                                       actions=[self._go_to(Ref("data_file", key)) for key in trace.data_files])
        self.data_files_sheet.setVisible(bool(trace.data_files))
        rows = lineage_rows(self._explanation.lineage if self._explanation is not None else None)
        self.lineage_sheet.set_rows(rows)
        self.lineage_sheet.setVisible(bool(rows))
        self.notes_list.set_notes(trace.notes)
        self.notes_list.setVisible(bool(trace.notes))
        self.back_button.setVisible(len(self._history) > 1)
        self.back_button.setEnabled(len(self._history) > 1)

    def _link(self, quantity: Quantity) -> QPushButton | None:
        """The link at the end of an input's row: **Open** when its source
        is another trace of the explanation, **Go to** when it names
        something the window opens, else None."""
        target = quantity.source[len("trace: "):] if quantity.source.startswith("trace: ") else None
        link = quantity.link
        if link is not None and link.kind == "trace" and self._explanation is not None \
                and self._explanation.find(link.name) is not None:
            target = link.name
        if target is not None and self._explanation is not None and self._explanation.find(target) is not None:
            button = set_role(QPushButton("Open"), variant="ghost")
            button.setToolTip(f"How {target} was computed")
            button.setAccessibleName(f"Open {target}")
            button.clicked.connect(lambda _checked=False, quantity=target: self.open(quantity))
            self.open_buttons[target] = button
            return button
        if link is not None and link.kind in NAVIGABLE:
            return self._go_to(link)
        return None

    def _go_to(self, ref: Ref) -> QPushButton:
        """**Go to** what ``ref`` names: the panel sends it, the window opens it."""
        button = set_role(QPushButton("Go to"), variant="ghost")
        button.setToolTip(f"Open the {_REF_TEXT.get(ref.kind, ref.kind)} {ref.name}")
        button.setAccessibleName(f"Go to {ref.name}")
        button.clicked.connect(lambda _checked=False, ref=ref: self.source_requested.emit(ref))
        self.go_buttons.append(button)
        return button
