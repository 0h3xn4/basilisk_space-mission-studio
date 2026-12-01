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

The panel shows the result, the equation and its reference, each input
and intermediate with its value, unit and source, and the notes. Each input
takes two lines, so a narrow panel shows its source without scrolling
sideways. An input that is another number of the same explanation (source
``trace: ...``) has an Open button to that number's trace; Back returns. Copy puts the text on the
clipboard, as ``--explain`` prints it.

Trace record version 2 (slices TR-R1a-11 to TR-R1a-13, decision TR-21):
the panel also shows the kind of the number and the selectable model in
effect; the equation's catalogue entry (``engine.equations``) with its
model page; for a series or one of its samples, the series' lineage
(``engine.lineage``) as a value sheet; and **Copy JSON** (the trace record).
An input whose source names a scenario field, a parameter or a series
has **Go to**: the panel emits ``source_requested(Ref)`` and the window
opens what it names.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import json

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ..engine import equations
from ..engine.trace import Quantity, Trace
from .theme import SPACE, mono_font, set_role
from .value_sheet import ValueSheet
from .widgets import EmptyState

#: The ref kinds the window can open (``MainWindow.open_source``); a trace opens in the panel itself.
NAVIGABLE = ("field", "parameter", "series")


@dataclass
class Explanation:
    """The number asked about (``traces[0]``) and the ones it is built from."""

    title: str  # where it was asked from, e.g. "Budget: sat-1"
    traces: list[Trace] = field(default_factory=list)
    lineage: object = None  # engine.lineage.SeriesLineage of the series the number belongs to, if any

    def find(self, quantity: str) -> Trace | None:
        """The trace of ``quantity`` (or with that id)."""
        return next((trace for trace in self.traces if quantity in (trace.quantity, trace.id) and quantity), None)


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


def _value_text(value) -> str:
    if value is None:
        return "-"
    return f"{value:.10g}" if isinstance(value, float) else str(value)


class CalculationPanel(QWidget):
    """See this module's docstring. ``source_requested(Ref)``: **Go to**
    on an input whose source names a field, a parameter or a series."""

    source_requested = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._explanation: Explanation | None = None
        self._history: list[Trace] = []
        self.value_labels: list[QLabel] = []  # per input and intermediate: "symbol = value unit  what"
        self.source_labels: list[QLabel] = []  # and where it came from
        self.open_buttons: dict[str, QPushButton] = {}  # by the trace each opens
        self.go_buttons: list[QPushButton] = []  # per input whose source the window can open
        layout = QVBoxLayout(self)
        layout.setContentsMargins(SPACE["md"], SPACE["md"], SPACE["md"], SPACE["md"])
        layout.setSpacing(SPACE["sm"])
        self.empty_label = EmptyState("No calculation shown", "Choose Show calculation beside a computed number to "
                                      "see how it was computed: the equation, each input with its unit and source, "
                                      "and the standard it comes from.", compact=True)
        layout.addWidget(self.empty_label)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(SPACE["sm"])
        self.context_label = QLabel()
        set_role(self.context_label, tone="secondary")
        body.addWidget(self.context_label)
        self.result_label = QLabel()
        self.result_label.setWordWrap(True)
        set_role(self.result_label, role="strong")
        self.result_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.result_label)
        self.equation_label = QLabel()
        self.equation_label.setWordWrap(True)
        self.equation_label.setFont(mono_font())
        self.equation_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        body.addWidget(self.equation_label)
        self.reference_label = QLabel()
        self.reference_label.setWordWrap(True)
        set_role(self.reference_label, tone="secondary")
        body.addWidget(self.reference_label)
        # The catalogue entry and its model page, the kind and the model (trace record version 2).
        self.catalogue_label = QLabel()
        self.catalogue_label.setWordWrap(True)
        self.catalogue_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        set_role(self.catalogue_label, tone="secondary")
        body.addWidget(self.catalogue_label)
        self.lineage_sheet = ValueSheet("How the series was made")
        self.lineage_sheet.setVisible(False)
        self.notes_label = QLabel()
        self.notes_label.setWordWrap(True)
        set_role(self.notes_label, tone="secondary")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        quantities = QWidget()
        self._quantities = QVBoxLayout(quantities)
        self._quantities.setContentsMargins(0, 0, 0, 0)
        self._quantities.setSpacing(SPACE["xs"])
        scroll.setWidget(quantities)
        body.addWidget(scroll, 1)
        buttons = QHBoxLayout()
        self.back_button = QPushButton("Back")
        self.back_button.setToolTip("The number this one was opened from")
        self.back_button.clicked.connect(self.back)
        buttons.addWidget(self.back_button)
        buttons.addStretch(1)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy this explanation as text, as --explain prints it")
        self.copy_button.clicked.connect(self.copy)
        buttons.addWidget(self.copy_button)
        self.copy_json_button = QPushButton("Copy JSON")
        self.copy_json_button.setToolTip("Copy this trace as its JSON record (trace record version 2)")
        self.copy_json_button.clicked.connect(self.copy_json)
        buttons.addWidget(self.copy_json_button)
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
            record = self.trace.to_dict()
            if self._explanation is not None and self._explanation.lineage is not None:
                record["lineage"] = self._explanation.lineage.to_dict()
            QApplication.clipboard().setText(json.dumps(record, indent=2, default=str))

    def _show(self, trace: Trace) -> None:
        self._history.append(trace)
        self._render(trace)

    def _render(self, trace: Trace) -> None:
        self.empty_label.setVisible(False)
        self.body.setVisible(True)
        self.context_label.setText(self._explanation.title if self._explanation is not None else "")
        self.result_label.setText(f"{trace.quantity}: {trace.symbol} = {_value_text(trace.value)} {trace.unit}")
        self.equation_label.setText(trace.equation)
        self.reference_label.setText(f"From: {trace.reference}")
        entry = equations.equation(trace.equation_id)
        details = []
        if entry is not None:
            details.append(f"Equation: {entry.title} ({entry.id}); model page: {entry.docs}")
        if trace.kind != "analysis":
            details.append(f"Kind: {trace.kind}")
        if trace.model is not None:
            details.append(f"Model: {trace.model.name} = {trace.model.choice}"
                           + (f" (plugin {trace.model.plugin})" if trace.model.plugin else ""))
        if trace.code is not None and trace.code.module:
            details.append(f"Computed by: {trace.code.module}.{trace.code.function} ({trace.code.version})")
        self.catalogue_label.setText("\n".join(details))
        self.catalogue_label.setVisible(bool(details))
        self._clear_quantities()
        for heading, quantities in (("Inputs", trace.inputs), ("Intermediates", trace.intermediates)):
            if quantities:
                label = QLabel(heading)
                set_role(label, role="strong")
                self._quantities.addWidget(label)
                for quantity in quantities:
                    self._add_quantity(quantity)
        rows = lineage_rows(self._explanation.lineage if self._explanation is not None else None)
        self.lineage_sheet.set_rows(rows)
        self.lineage_sheet.setVisible(bool(rows))
        self._quantities.addWidget(self.lineage_sheet)
        self._quantities.addWidget(self.notes_label)
        self.notes_label.setText("\n".join(f"Note: {note}" for note in trace.notes))
        self.notes_label.setVisible(bool(trace.notes))
        self._quantities.addStretch(1)
        self.back_button.setEnabled(len(self._history) > 1)

    def _clear_quantities(self) -> None:
        self.value_labels, self.source_labels, self.open_buttons, self.go_buttons = [], [], {}, []
        while self._quantities.count():
            item = self._quantities.takeAt(0)
            widget = item.widget()
            if widget is not None and widget not in (self.notes_label, self.lineage_sheet):
                widget.setParent(None)
                widget.deleteLater()
            elif item.layout() is not None:
                _delete_layout(item.layout())

    def _add_quantity(self, quantity: Quantity) -> None:
        """Two lines: the value with its meaning, then its source; an
        Open button when the source is another trace of the explanation."""
        value = QLabel(f"{quantity.symbol} = {_value_text(quantity.value)} {quantity.unit}   {quantity.name}")
        value.setWordWrap(True)
        value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.value_labels.append(value)
        self._quantities.addWidget(value)
        source = QLabel(quantity.source or "(source not recorded)")
        source.setWordWrap(True)
        source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        set_role(source, tone="secondary")
        self.source_labels.append(source)
        target = quantity.source[len("trace: "):] if quantity.source.startswith("trace: ") else None
        link = quantity.link
        if link is not None and link.kind == "trace" and self._explanation is not None \
                and self._explanation.find(link.name) is not None:
            target = link.name
        if target is None or self._explanation is None or self._explanation.find(target) is None:
            if link is not None and link.kind in NAVIGABLE:
                row = QHBoxLayout()
                row.setContentsMargins(SPACE["md"], 0, 0, SPACE["xs"])
                row.addWidget(source, 1)
                button = QPushButton("Go to")
                set_role(button, variant="ghost")
                button.setToolTip(f"Open the {link.kind} {link.name}")
                button.setAccessibleName(f"Go to {link.name}")
                button.clicked.connect(lambda _checked=False, ref=link: self.source_requested.emit(ref))
                row.addWidget(button)
                self.go_buttons.append(button)
                self._quantities.addLayout(row)
                return
            source.setContentsMargins(SPACE["md"], 0, 0, SPACE["xs"])
            self._quantities.addWidget(source)
            return
        row = QHBoxLayout()
        row.setContentsMargins(SPACE["md"], 0, 0, SPACE["xs"])
        row.addWidget(source, 1)
        button = QPushButton("Open")
        set_role(button, variant="ghost")
        button.setToolTip(f"How {target} was computed")
        button.setAccessibleName(f"Open {target}")
        button.clicked.connect(lambda _checked=False, quantity=target: self.open(quantity))
        row.addWidget(button)
        self.open_buttons[target] = button
        self._quantities.addLayout(row)


def _delete_layout(layout) -> None:
    while layout.count():
        widget = layout.takeAt(0).widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
    layout.deleteLater()
