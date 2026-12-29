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

Under the lineage of a recorded sample of a Basilisk series of the run
shown (:meth:`CalculationPanel.set_run`), **Trace inputs at this time**
starts a deep trace (``engine.deep_trace``; slice TR-R1b-16, decision
TR-62) in a worker (``run_worker.DeepTraceWorker``), with a progress bar
and **Cancel**. The result is a value sheet of the sample (recorded, run
again, and how well they agree) and one value sheet per message that fed
the series' module, field by field. **Copy JSON** and **Export...** then
hold it too, under ``deep_trace``.

A series whose module, message or values an override of the run shown
replaces says so in an "Overridden by" row of its lineage (slice
TR-R6-18). Under the lineage of a series that a module of the run shown makes,
**Values the scenario does not give** lists the module's values from the
run's build journal that an engine default, Basilisk or an override gave,
each with **Override...** where a value override can replace it
(``override_requested(dict)``: the journal entry; slice TR-R6-16,
decision OV-21). The window opens the same dialog as Run › Pipeline's.

An input that is another number of the same explanation (source
``trace: ...``) has **Open** to that number's trace; **Back** returns. An
input whose source names a scenario field, a parameter, a constant, a
series or a Monte Carlo run (``run_input``, slice TR-R1b-12), and each
data file, has **Go to**: the panel emits ``source_requested(Ref)`` and
the window opens what it names (slice TR-R1a-12). The panel lists at
most :data:`MAX_INPUT_ROWS` inputs (a statistic of a large batch has one
per run) and says how many more there are. **Copy** puts the text on the clipboard, as ``--explain``
prints it; **Copy JSON** the trace record; **Export...** writes the same
record to a ``.json`` file, in a worker (slice TR-R1a-13).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import json
from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QScrollArea,
                               QVBoxLayout, QWidget)

from ..engine import equations
from ..engine.reference_data import data_file_kind
from ..engine.results import QUATERNION_COLUMNS, QUATERNION_LABELS
from ..engine.trace import Quantity, Ref, Trace
from . import override_dialog
from .feedback import report
from .theme import SPACE, set_role
from .value_sheet import NoteList, ValueSheet
from .widgets import EmptyState

#: The ref kinds the window can open (``MainWindow.open_source``); a trace opens in the panel itself.
NAVIGABLE = ("field", "parameter", "constant", "series", "data_file", "run_input")

#: How a tooltip names each kind of ref.
_REF_TEXT = {"field": "scenario field", "parameter": "parameter", "constant": "constant", "series": "series",
             "data_file": "reference data file", "run_input": "drawn values and seeds of the Monte Carlo run in"}

#: The panel lists at most this many inputs (a Monte Carlo statistic has one per run, up to 100 000; decision
#: TR-71). A line under the list says how many more there are; Copy, Copy JSON and Export... hold them all.
MAX_INPUT_ROWS = 100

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


DEFAULT_SOURCE_TEXT = {"engine_default": "Engine default", "basilisk_default": "Basilisk default",
                       "override": "Override"}


def default_entries(lineage, record) -> list[dict]:
    """The build journal entries of the module that made the series
    (``lineage.model_tag``) in the ``pipeline.json`` record ``record`` (a
    run's ``ResultSet.pipeline``) whose value the scenario does not give:
    an engine default, a Basilisk default or an override; the last entry of
    each attribute. Empty without a lineage, a tag or a journal."""
    tag = getattr(lineage, "model_tag", "") if lineage is not None else ""
    journal = (record or {}).get("journal") if isinstance(record, dict) else None
    if not tag or not journal:
        return []
    last: dict[str, dict] = {}
    for entry in journal:
        if entry.get("module") == tag:
            last[entry["attribute"]] = entry
    return [entry for entry in last.values() if entry["source"] in override_dialog.OVERRIDABLE]


def overridden_rows(lineage, record) -> list[tuple[str, str, str]]:
    """The lineage's "Overridden by" rows (slice TR-R6-18, decision
    OV-26): each override of the run shown (its ``pipeline.json``
    record) of the module that made the series, of the message it is
    recorded from, or of one of the module's values."""
    tag = getattr(lineage, "model_tag", "") if lineage is not None else ""
    if not tag or not isinstance(record, dict) or not record.get("overrides"):
        return []
    from ..engine import pipeline_export

    rows = []
    for mark in pipeline_export.overrides_of(record, tag):
        kind = {"value": "value", "message": "file", "module": "plugin"}.get(mark["kind"], mark["kind"])
        message_of_another = mark["kind"] == "message" and mark["target"] != f"{tag}.{lineage.message}"
        if not message_of_another:
            rows.append(("Overridden by", f"{mark['target']}: {kind} {mark['by']} ({mark['reason']})", ""))
    return rows


def default_rows(entries: list[dict]) -> list[tuple[str, str, str]]:
    """The value-sheet rows (attribute, value, unit) of :func:`default_entries`."""
    return [(entry["attribute"], value_text(entry["value"]) if entry["value"] is not None else "-",
             entry.get("unit") or "") for entry in entries]


def default_sources(entries: list[dict]) -> list[str]:
    """The line under each row of :func:`default_entries`: where its value came from."""
    return [": ".join(part for part in (DEFAULT_SOURCE_TEXT.get(entry["source"], entry["source"]),
                                        entry.get("detail") or "") if part) for entry in entries]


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
_DEEP_TRACES: set = set()  # the deep-trace threads running, kept until each ends
_PROGRESS_STEPS = 1000  # the progress bar's range


def recorded_sample(trace: Trace | None) -> tuple[str, int, int] | None:
    """``(series, column, index)`` of a trace of one recorded sample
    (``engine.point_trace.sample_at``), else None."""
    if trace is None or trace.kind != "sample" or trace.equation_id != "point.recorded_sample" \
            or not trace.id.startswith("sample/"):
        return None
    name, column, index = (trace.id[len("sample/"):].rsplit("/", 2) + ["", ""])[:3]
    try:
        return name, int(column), int(index)
    except ValueError:
        return None


def deep_summary_rows(found) -> list[tuple[str, str, str]]:
    """The sample of a deep trace (``engine.deep_trace.DeepTrace``) as
    value-sheet rows: where and when, each column recorded and run again,
    the difference as a fraction of the scale, and the agreement."""
    verdict = (f"agrees, within {found.tolerance:g} of the scale" if found.agrees
               else f"differs by more than {found.tolerance:g} of the scale")
    rows = [("Module", found.module, ""), ("Time", f"{found.time_s:.9g}", "s"), ("Sample", str(found.index), "")]
    samples = {column: values for column, *values in zip(found.columns, found.recorded, found.recomputed)}
    names = QUATERNION_LABELS if tuple(found.columns) == QUATERNION_COLUMNS else {c: c for c in found.columns}
    for recorded_name, column in names.items():
        recorded, again = samples[recorded_name]
        rows += [(f"{column}, recorded", f"{recorded:.9g}", found.units), (f"{column}, run again", f"{again:.9g}",
                                                                           found.units)]
    return rows + [("Difference / scale", f"{found.relative_difference:.3g}", ""), ("Agreement", verdict, "")]


def _lines(text: str) -> str:
    """A field's value for the 320 px dock: a vector one element per
    line, a matrix too, row after row."""
    return text.replace("; ", "\n").replace(", ", "\n")


def message_rows(message) -> tuple[list[tuple[str, str, str]], list[str]]:
    """One upstream message (``engine.deep_trace.UpstreamMessage``) as
    value-sheet rows and the source line of each (a field's note)."""
    rows = [("Payload", message.payload_type, "")]
    sources = ["read by " + ", ".join(message.readers) if message.readers else ""]  # the line spans the dock
    if message.note:
        rows.append(("Note", message.note, ""))
        sources.append("")
    for item in message.fields:
        rows.append((item.name, _lines(item.text), ""))
        sources.append(item.note)
    return rows, sources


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
    entry's ``docs`` ("docs/models/<page>.md#<anchor>").
    ``override_requested(dict)``: **Override...** on a value the scenario
    does not give, with its journal entry (slice TR-R6-16)."""

    source_requested = Signal(object)
    model_page_requested = Signal(str)
    override_requested = Signal(dict)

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
        self.more_inputs_label = _label(tone="secondary")
        column.addWidget(self.more_inputs_label)
        self.intermediates_sheet = ValueSheet("Intermediates")
        column.addWidget(self.intermediates_sheet)
        self.data_files_sheet = ValueSheet("Data files", wrap=True)
        column.addWidget(self.data_files_sheet)
        self.lineage_sheet = ValueSheet("How the series was made", wrap=True)
        column.addWidget(self.lineage_sheet)
        self.defaults_sheet = ValueSheet("Values the scenario does not give", wrap=True)
        column.addWidget(self.defaults_sheet)
        self.override_buttons: dict[str, QPushButton] = {}
        column.addWidget(self._make_deep_trace())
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

    def _make_deep_trace(self) -> QWidget:
        """The deep trace's part of the lineage section (module docstring)."""
        self._run: tuple | None = None  # (scenario as run, result, model base dir) of the run shown
        self._deep_worker = None
        self._deep_for: str | None = None  # the id of the trace the deep trace runs or ran for
        self.deep_trace_result = None  # engine.deep_trace.DeepTrace shown, or None
        self.deep_sheets: list[ValueSheet] = []
        self.deep_box = box = QWidget()
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(SPACE["sm"])
        row = QHBoxLayout()
        self.deep_button = QPushButton("Trace inputs at this time")
        self.deep_button.setToolTip("Run the scenario again to this sample, then show each message that fed the "
                                    "series' module at this time, field by field")
        self.deep_button.clicked.connect(self.trace_inputs)
        row.addWidget(self.deep_button)
        self.deep_progress = QProgressBar()
        self.deep_progress.setRange(0, _PROGRESS_STEPS)
        self.deep_progress.setTextVisible(False)
        self.deep_progress.setAccessibleName("Deep trace progress")
        row.addWidget(self.deep_progress, 1)
        self.deep_cancel_button = set_role(QPushButton("Cancel"), variant="ghost")
        self.deep_cancel_button.setToolTip("Stop the run again; nothing is shown")
        self.deep_cancel_button.clicked.connect(self.cancel_deep_trace)
        row.addWidget(self.deep_cancel_button)
        row.addStretch(0)
        column.addLayout(row)
        self.deep_status_label = _label(tone="secondary")
        column.addWidget(self.deep_status_label)
        self.deep_warnings = NoteList("warning")
        column.addWidget(self.deep_warnings)
        self.deep_summary_sheet = ValueSheet("Inputs at this time", wrap=True)
        column.addWidget(self.deep_summary_sheet)
        self.deep_sheets_box = QWidget()
        self.deep_sheets_layout = QVBoxLayout(self.deep_sheets_box)
        self.deep_sheets_layout.setContentsMargins(0, 0, 0, 0)
        self.deep_sheets_layout.setSpacing(SPACE["md"])
        column.addWidget(self.deep_sheets_box)
        self.deep_notes = NoteList("note")
        column.addWidget(self.deep_notes)
        self._show_deep_trace(None)
        self._set_deep_running(False)
        box.setVisible(False)
        return box

    # -- what it shows ------------------------------------------------------------------------
    def set_run(self, scenario, result, model_base_dir=None) -> None:
        """The run shown: its scenario as run, its ``ResultSet`` and the
        folder of its model files. A recorded sample of one of its Basilisk
        series offers **Trace inputs at this time**. None: no run."""
        self._run = None if scenario is None or result is None else (scenario, result, model_base_dir)
        if self.trace is not None:
            self._render(self.trace)

    def deep_trace_target(self) -> tuple | None:
        """``(series, index)`` of the run shown for the trace shown, when a
        deep trace can be asked for it: a recorded sample of a series that a
        Basilisk module writes, with the same value in the run shown."""
        sample = recorded_sample(self.trace)
        lineage = self._explanation.lineage if self._explanation is not None else None
        if sample is None or self._run is None or lineage is None or lineage.producer != "basilisk_message":
            return None
        name, column, index = sample
        series = self._run[1].series.get(name)
        if series is None or not 0 <= index < len(series.time_s):
            return None
        data = series.data.reshape(len(series.time_s), -1)
        if column >= data.shape[1] or float(data[index, column]) != float(self.trace.value):
            return None  # another run is shown than the one this sample is of
        return series, index

    def trace_inputs(self) -> bool:
        """Trace inputs at this time: start the deep trace in a worker.
        False when none can be asked for, or one runs."""
        target = self.deep_trace_target()
        if target is None or self._deep_worker is not None:
            return False
        from .run_worker import DeepTraceWorker

        series, index = target
        scenario, result, base_dir = self._run
        time_s = float(series.time_s[index])  # [s]
        worker = self._deep_worker = DeepTraceWorker(scenario, result.provenance, series, time_s, base_dir)
        self._deep_for = self.trace.id
        worker.fraction.connect(lambda fraction: self.deep_progress.setValue(round(fraction * _PROGRESS_STEPS)))
        worker.finished_ok.connect(lambda found, worker=worker: self._on_deep_trace(worker, found))
        worker.failed.connect(lambda message, worker=worker: self._on_deep_failed(worker, message))
        worker.cancelled.connect(lambda worker=worker: self._on_deep_failed(worker, None))
        _DEEP_TRACES.add(worker)
        worker.finished.connect(lambda: _DEEP_TRACES.discard(worker))
        self._show_deep_trace(None)
        self.deep_status_label.setText(f"Running the scenario again to t = {time_s:.9g} s...")
        self.deep_status_label.setVisible(True)
        self._set_deep_running(True)
        worker.start()
        return True

    def cancel_deep_trace(self) -> None:
        """Cancel: the worker stops at the next part of its run."""
        if self._deep_worker is not None:
            self._deep_worker.request_cancel()
            self.deep_status_label.setText("Cancelling...")

    def wait_for_deep_trace(self, timeout_ms: int = 120000) -> None:  # [ms]
        """Wait for a deep trace that runs (for tests)."""
        worker = self._deep_worker
        if worker is not None:
            worker.wait(timeout_ms)
            QApplication.processEvents()

    def _set_deep_running(self, running: bool) -> None:
        self.deep_button.setEnabled(not running)
        self.deep_progress.setVisible(running)
        self.deep_cancel_button.setVisible(running)
        if running:
            self.deep_progress.setValue(0)

    def _end_deep_trace(self, worker) -> bool:
        """The worker ended; True when its result is for the trace shown."""
        if worker is self._deep_worker:
            self._deep_worker = None
            self._set_deep_running(False)
        return self.trace is not None and self._deep_for == self.trace.id

    def _on_deep_trace(self, worker, found) -> None:
        if self._end_deep_trace(worker):
            self._show_deep_trace(found)

    def _on_deep_failed(self, worker, message: str | None) -> None:
        if not self._end_deep_trace(worker):
            return
        self._show_deep_trace(None)
        self.deep_status_label.setText("Cancelled: nothing was traced." if message is None
                                       else f"No deep trace: {message}")
        self.deep_status_label.setVisible(True)

    def _show_deep_trace(self, found) -> None:
        """Show the deep trace ``found``, or nothing (None)."""
        self.deep_trace_result = found
        for sheet in self.deep_sheets:
            self.deep_sheets_layout.removeWidget(sheet)
            sheet.hide()
            sheet.deleteLater()
        self.deep_sheets = []
        self.deep_status_label.setVisible(False)
        self.deep_summary_sheet.setVisible(found is not None)
        self.deep_warnings.set_notes([] if found is None or found.agrees else [
            "The run again does not give the recorded sample: the inputs below may not be the ones of the run. "
            "The scenario, the reference data or the platform may differ."])
        self.deep_warnings.setVisible(found is not None and not found.agrees)
        self.deep_notes.set_notes(list(found.notes) if found is not None else [])
        self.deep_notes.setVisible(bool(found is not None and found.notes))
        if found is None:
            return
        self.deep_summary_sheet.set_rows(deep_summary_rows(found))
        for message in found.upstream:
            rows, sources = message_rows(message)
            sheet = ValueSheet(message.name, wrap=True)
            sheet.set_rows(rows, sources=sources)
            self.deep_sheets_layout.addWidget(sheet)
            self.deep_sheets.append(sheet)
        if not found.upstream:
            self.deep_status_label.setText("No message feeds this module: its value comes from its own state.")
            self.deep_status_label.setVisible(True)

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
        if self.deep_trace_result is not None and self._deep_for == self.trace.id:
            record["deep_trace"] = self.deep_trace_result.to_dict()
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
        listed = trace.inputs[:MAX_INPUT_ROWS]
        more = len(trace.inputs) - len(listed)
        self.more_inputs_label.setText(f"{more} more inputs, not listed here: Copy, Copy JSON and Export... hold "
                                       f"all {len(trace.inputs)}." if more else "")
        self.more_inputs_label.setVisible(bool(more))
        for sheet, quantities in ((self.inputs_sheet, listed), (self.intermediates_sheet, trace.intermediates)):
            sheet.set_rows([quantity_row(q) for q in quantities],
                           sources=[q.source or "(source not recorded)" for q in quantities],
                           actions=[self._link(q) for q in quantities])
            sheet.setVisible(bool(quantities))
            self.source_labels += sheet.source_labels
        self.data_files_sheet.set_rows([(key, data_file_kind(key), "") for key in trace.data_files],
                                       actions=[self._go_to(Ref("data_file", key)) for key in trace.data_files])
        self.data_files_sheet.setVisible(bool(trace.data_files))
        lineage = self._explanation.lineage if self._explanation is not None else None
        rows = lineage_rows(lineage)
        if rows and self._run is not None:
            rows += overridden_rows(lineage, getattr(self._run[1], "pipeline", None))
        self.lineage_sheet.set_rows(rows)
        self.lineage_sheet.setVisible(bool(rows))
        entries = default_entries(self._explanation.lineage if self._explanation is not None else None,
                                  getattr(self._run[1], "pipeline", None) if self._run is not None else None)
        self.override_buttons = {}
        self.defaults_sheet.set_rows(default_rows(entries), sources=default_sources(entries),
                                     actions=[self._override_button(entry) for entry in entries])
        self.defaults_sheet.setVisible(bool(entries))
        if self._deep_for != trace.id:
            if self._deep_worker is not None:
                self.cancel_deep_trace()
            self._show_deep_trace(None)
        self.deep_box.setVisible(self.deep_trace_target() is not None)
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

    def _override_button(self, entry: dict) -> QPushButton | None:
        """**Override...** at the end of a value's row, where a value
        override can replace it (:func:`override_dialog.offer`)."""
        if override_dialog.offer(entry):
            return None
        target = f"{entry['module']}.{entry['attribute']}"
        button = set_role(QPushButton("Override..."), variant="ghost")
        button.setToolTip(f"Replace the value of {target} in the scenario, with a reason")
        button.setAccessibleName(f"Override {target}")
        button.clicked.connect(lambda _checked=False, entry=dict(entry): self.override_requested.emit(entry))
        self.override_buttons[entry["attribute"]] = button
        return button

    def _go_to(self, ref: Ref) -> QPushButton:
        """**Go to** what ``ref`` names: the panel sends it, the window opens it."""
        button = set_role(QPushButton("Go to"), variant="ghost")
        button.setToolTip(f"Open the {_REF_TEXT.get(ref.kind, ref.kind)} {ref.name}")
        button.setAccessibleName(f"Go to {ref.name}")
        button.clicked.connect(lambda _checked=False, ref=ref: self.source_requested.emit(ref))
        self.go_buttons.append(button)
        return button
