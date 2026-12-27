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

"""The panels of the app shell's workspace (UX/UI Standard, "Target layout";
docs/ux-audit.md U-02, U-05, U-23):

* :class:`InspectorWidget` -- the focused field: its label, value, allowed
  range and help text, its source and the module attributes that use it
  (a right dock).
* :class:`ProblemsWidget` -- the scenario's validation error and plausibility
  warnings as a table (severity, ID, object, message; the Problems panel at
  the bottom); Enter or a double-click opens where one is fixed.
* :class:`LogViewWidget` -- the session's log, filterable by level and text
  (the *Log* tab). :func:`install_log_view` attaches it to the root logger.
"""

from __future__ import annotations

import logging
import re
import time
from collections import deque
from dataclasses import dataclass
from collections.abc import Sequence

from PySide6.QtCore import (QAbstractTableModel, QModelIndex, QObject, QSortFilterProxyModel, Qt, QTimer, QUrl,
                            Signal)
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QAbstractItemView, QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QDoubleSpinBox,
                               QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QSpinBox, QTabBar, QTableView, QTextEdit, QVBoxLayout, QWidget)

from ..engine.findings import explanation_lines, level as warning_level
from ..schema.fields import FieldAt, field_at, used_by
from . import units
from .feedback import row_label
from . import trace_affordance
from .calculation_panel import value_text, quantity_row
from .field_paths import path_of
from .native_pages import is_number, number
from .problem_location import JSON_VIEW, MISSION_SEQUENCE, PROPAGATION, SCENARIO, SPACECRAFT, locate
from .theme import SPACE, TOKENS, icon, mono_font
from .value_sheet import ValueSheet, ValueTable
from .widgets import ComboBox, EmptyState, set_table_look


def _plain(text: str) -> str:
    """A tooltip's text without its HTML."""
    return re.sub(r"<[^>]+>", "", text or "").replace("&nbsp;", " ").strip()


# -- Inspector ----------------------------------------------------------------

def field_label(widget: QWidget) -> str:
    """The label a form gives ``widget`` (or the row holding it), else its
    accessible name, else a check box's own text, else ""."""
    nested = row_label(widget)
    if nested:
        return nested
    node = widget
    for _level in range(3):  # a field can sit in a row widget inside the form
        parent = node.parentWidget()
        if parent is None:
            break
        layout = parent.layout()
        if isinstance(layout, QFormLayout):
            label = layout.labelForField(node)
            if isinstance(label, QLabel):
                return (label.property("sms_full_label") or label.text()).rstrip(":").strip()
        node = parent
    if widget.accessibleName():
        return widget.accessibleName()
    if isinstance(widget, QCheckBox):
        return widget.text()
    return ""


def field_value(widget: QWidget) -> str:
    if isinstance(widget, QAbstractSpinBox):
        return widget.text()
    if isinstance(widget, QLineEdit):
        return widget.text()
    if isinstance(widget, QComboBox):
        return widget.currentText()
    if isinstance(widget, QCheckBox):
        return "on" if widget.isChecked() else "off"
    if isinstance(widget, (QPlainTextEdit, QTextEdit)):
        text = widget.toPlainText()
        return text if len(text) <= 200 else text[:200] + "..."
    return ""


_FIELD_TYPES = (QAbstractSpinBox, QLineEdit, QComboBox, QCheckBox, QPlainTextEdit, QTextEdit)


def inspected_field(widget: QWidget | None) -> QWidget | None:
    """The field the Inspector shows for ``widget`` focused: the widget
    itself when it is a field (a value box, text field, choice or check
    box), the box holding it when it is a box's own line edit; None for
    any other control (a button, a tab bar, the rail, a plot)."""
    if widget is None:
        return None
    parent = widget.parentWidget()
    if isinstance(widget, QLineEdit) and isinstance(parent, (QAbstractSpinBox, QComboBox)):
        widget = parent
    if is_number(widget):
        return number(widget)
    return widget if isinstance(widget, _FIELD_TYPES) else None


def field_range(widget: QWidget) -> str:
    if isinstance(widget, (QSpinBox, QDoubleSpinBox)) or is_number(widget):
        suffix = widget.suffix().strip()
        unit = f" {suffix}" if suffix else ""
        return f"{widget.minimum():g} to {widget.maximum():g}{unit}"
    return ""


def _clean_value(widget: QWidget) -> str:
    """The value a widget shows, without its unit (a spin box's suffix)."""
    if isinstance(widget, QAbstractSpinBox) and widget.specialValueText() and widget.text() == \
            widget.specialValueText():
        return widget.text()
    if isinstance(widget, QAbstractSpinBox):
        return widget.cleanText().strip()
    return field_value(widget)


def scenario_field_rows(found: FieldAt, widget: QWidget) -> list[tuple[str, str, str]]:
    """The Inspector's sheet of a tagged field (slice TR-R1a-20): the field,
    its value, default and allowed values with the unit, the help of
    ``field_help.json`` (else the widget's tooltip) and the page that
    describes the record's fields."""
    unit = units.display(found.unit) or found.unit if found.unit not in ("", "-") else ""
    info = found.info
    default = "-"
    if info is not None and not found.key:
        default = "required" if info.required else info.default or "-"
    allowed = ", ".join(info.choices) if info is not None and info.choices and not found.key else ""
    allowed = allowed or field_range(widget)
    if allowed and widget is not None and (isinstance(widget, (QSpinBox, QDoubleSpinBox)) or is_number(widget)):
        allowed = f"{widget.minimum():g} to {widget.maximum():g}"  # the unit is in its column
    help_text = (info.help if info is not None and not found.key else "") or _plain(widget.toolTip())
    component = f" [{found.index}]" if found.index is not None else ""
    return [("Field", f"{found.record}.{found.name}{component}", ""),
            ("Value", _clean_value(widget) or "-", unit),
            ("Default", default, unit if default not in ("-", "required") else ""),
            ("Allowed", allowed or "-", unit if allowed and not (info and info.choices) else ""),
            ("Help", help_text or "-", ""),
            ("Docs", found.docs, "")]


USED_BY_HEADERS = ["Module", "Attribute", "Unit", "Set from", "Templates"]
NOT_USED = "No template's build sets this field."


def template_ranges(numbers: Sequence[str]) -> str:
    """The template numbers as runs: ``["01", "02", "03", "05"]`` gives
    ``"01-03, 05"``."""
    values = sorted({int(number) for number in numbers if str(number).isdigit()})
    width = max((len(str(number)) for number in numbers), default=2)
    runs: list[str] = []
    start = previous = None
    for value in values + [None]:
        if previous is not None and value == previous + 1:
            previous = value
            continue
        if start is not None:
            runs.append(f"{start:0{width}d}" if start == previous else f"{start:0{width}d}-{previous:0{width}d}")
        start = previous = value
    return ", ".join(runs) or "-"


def used_by_rows(path: str) -> list[list[str]]:
    """The Inspector's Used by rows of the scenario field at ``path``
    (slice TR-R2-20): the module, its attribute, the attribute's unit, the
    fields that set it (the one listed, then the others with it) and the
    templates whose build sets it (``schema.fields.used_by``)."""
    rows = []
    for entry in used_by(path):
        unit = entry.get("unit") or ""
        unit = units.display(unit) or unit if unit not in ("", "-") else ""
        sources = [entry.get("field", "")] + list(entry.get("with") or ())
        rows.append([entry.get("module", "") or "-", entry.get("attribute", "") or "-", unit,
                     ", ".join(source for source in sources if source) or "-",
                     template_ranges(entry.get("templates") or ())])
    return rows


class InspectorWidget(QWidget):
    """The focused field's details: label, value, allowed range and help;
    for a widget tagged with its scenario field (gui.field_paths), a sheet
    with the field's unit, default, allowed values, help and docs page,
    its source chain and the module attributes that use it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.empty_label = EmptyState("No field selected", "Select a field to see its value, allowed range and help "
                                      "here.", compact=True)
        layout.addWidget(self.empty_label)
        self.form = QWidget()
        form = QFormLayout(self.form)
        self.name_label = QLabel()
        self.name_label.setObjectName("inspectorName")
        self.name_label.setWordWrap(True)
        self.value_label = QLabel()
        self.value_label.setWordWrap(True)
        self.value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.range_label = QLabel()
        self.help_label = QLabel()
        self.help_label.setWordWrap(True)
        form.addRow("Field", self.name_label)
        form.addRow("Value", self.value_label)
        form.addRow("Allowed", self.range_label)
        form.addRow("Help", self.help_label)
        layout.addWidget(self.form)
        self.field_sheet = ValueSheet("Scenario field", wrap=True)
        self.field_sheet.setVisible(False)
        layout.addWidget(self.field_sheet)
        # Where the value comes from (TR-R1a-21): the window gives the scenario as edited and its history.
        self.source_sheet = ValueSheet("Source", wrap=True)
        self.source_sheet.setVisible(False)
        layout.addWidget(self.source_sheet)
        self.source_provider = None  # () -> (scenario, history entries), or None
        # The module attributes that the field sets in the templates' builds (TR-R2-20, decision TR-102).
        self.used_by_table = ValueTable("Used by", USED_BY_HEADERS)
        self.used_by_table.setVisible(False)
        layout.addWidget(self.used_by_table)
        # A number with a trace, selected (TR-R1a-22): its value, equation and inputs; the Trace panel has the rest.
        self.trace_sheet = ValueSheet(wrap=True, note=f"The full trace: {trace_affordance.SHORTCUT}")
        self.trace_sheet.setVisible(False)
        layout.addWidget(self.trace_sheet)
        self._traced: QWidget | None = None
        self.trace = None  # the trace shown, or None
        layout.addStretch(1)
        self.form.setVisible(False)
        self.path = ""  # the inspected widget's scenario path ("" for none)
        self._widget: QWidget | None = None

    def inspect(self, widget: QWidget | None) -> None:
        """Show ``widget``'s details when it is a field, else the empty
        state (G8: a button or tab bar showed "Value -, Allowed -, Help -")."""
        self._widget = inspected_field(widget)
        self._traced = trace_affordance.owner_of(widget) if self._widget is None else None
        self.refresh()

    def refresh(self) -> None:
        self.trace_sheet.setVisible(False)
        self.trace = None
        if self._widget is None and self._show_trace():
            return
        widget = self._widget
        try:
            alive = widget is not None and widget.isVisible() is not None
        except RuntimeError:  # its C++ object was deleted
            alive = False
        if not alive:
            self._widget = None
            self.path = ""
            self.empty_label.setVisible(True)
            self.form.setVisible(False)
            self.field_sheet.setVisible(False)
            self.source_sheet.setVisible(False)
            self.used_by_table.setVisible(False)
            return
        name = field_label(widget) or _plain(widget.toolTip()).split("\n")[0] or _shown_name(widget)
        self.name_label.setText(name)
        self.value_label.setText(field_value(widget) or "-")
        allowed = field_range(widget)
        self.range_label.setText(allowed or "-")
        self.help_label.setText(_plain(widget.toolTip()) or _plain(widget.whatsThis()) or "-")
        self.path = path_of(widget)
        # A path from the scenario, else from a spacecraft (its dialog outside the Scenario editor).
        found = (field_at(self.path) or field_at(self.path, "SpacecraftConfig")) if self.path else None
        if found is not None:
            self.field_sheet.set_rows(scenario_field_rows(found, widget))
        form = self.form.layout()
        for label in (self.value_label, self.range_label, self.help_label):  # the sheet shows them, with units
            form.setRowVisible(label, found is None)
        self.field_sheet.setVisible(found is not None)
        self._show_used_by(found)
        # The chain reads the whole scenario: after this event, never inside the focus change (it crashed
        # a window's teardown), and only for a field of the scenario.
        self.source_sheet.setVisible(False)
        if found is not None and field_at(self.path) is not None and self.source_provider is not None:
            QTimer.singleShot(0, self, self._show_source)
        self.empty_label.setVisible(False)
        self.form.setVisible(True)


    def _show_trace(self) -> bool:
        """The selected number's short trace (value, equation, inputs);
        False when it has none."""
        traced = self._traced
        try:
            explanation = trace_affordance.explanation_for(traced) if traced is not None else None
        except RuntimeError:  # its C++ object was deleted
            explanation = None
        if explanation is None or not explanation.traces:
            return False
        trace = explanation.traces[0]
        self.trace = trace
        self.trace_sheet.title_label.setText(trace.quantity)
        self.trace_sheet.title_label.setVisible(True)
        rows = [("Value", value_text(trace.value), trace.unit), ("Equation", trace.equation or "-", "")]
        self.trace_sheet.set_rows(rows + [quantity_row(quantity) for quantity in trace.inputs])
        self.path = ""
        for hidden in (self.empty_label, self.form, self.field_sheet, self.source_sheet, self.used_by_table):
            hidden.setVisible(False)
        self.trace_sheet.setVisible(True)
        return True

    def _show_used_by(self, found: FieldAt | None) -> None:
        """The Used by table of the inspected field (none for a widget
        without a scenario field). ``field_usage.json`` is read once and
        cached (``schema.fields.field_usage``), so the focus change reads no
        file again (design rule 6)."""
        if found is None:
            self.used_by_table.setVisible(False)
            return
        # A spacecraft dialog's path starts at the spacecraft: in the scenario, it is below spacecraft[].
        path = self.path if field_at(self.path) is not None else f"spacecraft[0].{self.path}"
        rows = used_by_rows(path)
        self.used_by_table.set_rows(rows)
        self.used_by_table.note_label.setText("" if rows else NOT_USED)
        self.used_by_table.note_label.setVisible(not rows)
        self.used_by_table.setVisible(True)

    def _show_source(self) -> None:
        """The Source sheet of the field inspected now (none when it left)."""
        widget = self._widget
        try:
            alive = widget is not None and widget.isVisible() is not None
        except RuntimeError:
            alive = False
        if not alive or not self.path or path_of(widget) != self.path:
            return
        chain = self._source_chain()
        self.source_sheet.set_rows([(step, text, "") for step, text in chain])
        self.source_sheet.setVisible(bool(chain))

    def _source_chain(self) -> list[tuple[str, str]]:
        """The inspected field's source chain (``history.source_chain``),
        or none without a scenario."""
        from .. import history

        if self.source_provider is None:
            return []
        try:
            scenario, entries = self.source_provider()
        except Exception:  # noqa: BLE001 -- a form that does not read yet: no chain, the Inspector stays
            return []
        return history.source_chain(scenario, self.path, entries) if scenario is not None else []


def _shown_name(widget: QWidget) -> str:
    """What a control without a label or tip shows of itself: a tab bar's
    current tab, a button's text, its accessible name; never its class
    name (the Inspector said "_TabBar")."""
    if isinstance(widget, QTabBar):
        return widget.tabText(widget.currentIndex()).replace("&", "")
    text = widget.text() if callable(getattr(widget, "text", None)) else ""
    return (text if isinstance(text, str) else "").replace("&", "") or widget.accessibleName() or "-"


# -- Problems -----------------------------------------------------------------

PROBLEM_COLUMNS = ("Severity", "ID", "Object", "Message")
# severity -> (word, icon, ink, rank): errors first, then results affected, warnings and notes (audit 2026-12
# HF-12: three levels of warning, engine.findings.level).
_SEVERITY = {"error": ("Error", "octagon-alert", "status.critical.text", 0),
             "results": ("Results affected", "circle-alert", "status.serious.text", 1),
             "warning": ("Warning", "triangle-alert", "status.caution.text", 2),
             "note": ("Note", "info", "text.secondary", 3)}
_AREA_OBJECT = {SCENARIO: "Scenario", PROPAGATION: "Propagation setup", MISSION_SEQUENCE: "Mission sequence",
                JSON_VIEW: "JSON"}


@dataclass(frozen=True)
class Problem:
    """One row of the Problems panel: ``text`` is the message as raised (it
    says where it is fixed), ``shown`` the message in the user's terms;
    ``field`` (the ID column) and ``obj`` come from where it is fixed."""

    severity: str  # "error", "results", "warning" or "note" (_SEVERITY)
    text: str
    shown: str
    field: str
    obj: str
    tip: str = ""  # its tooltip's first part, when the row brings one (a run warning's rule)


# A path in the window, as the engine writes one ("Settings > Reference data"): a name, ">" and a
# name with a capital. A comparison ("must be > 0") is not one.
_MESSAGE_PATH = re.compile(r"(?<=[\w.)]) > (?=[A-Z])")


def window_path(text: str) -> str:
    """``text`` with each path written as the window writes it, with "›"
    (UI audit UI-23, UI-40): the engine's messages, the command line and the
    Log keep ">"; the Problems panel shows "Settings › Reference data"."""
    return _MESSAGE_PATH.sub(" › ", text)


def problem_row(severity: str, text: str, shown: str, spacecraft: Sequence[str] = (),
                stations: Sequence[str] = (), tip: str = "", obj: str = "") -> Problem:
    """A problem with its ID (the field path it is about, "-" when it names
    none) and object (the scenario, the propagation setup, a spacecraft or
    a ground station, the mission sequence or the JSON page; ``obj`` when
    given, e.g. the run a run warning comes from). ``tip``: the tooltip's
    first part in place of the warning's rule."""
    location = locate(text, spacecraft, stations)
    shown = window_path(shown)
    if location is None:
        return Problem(severity, text, shown, "-", obj or "Scenario", tip)
    return Problem(severity, text, shown, location.path or "-", obj or _AREA_OBJECT.get(location.area, location.name),
                   tip)


class ProblemsModel(QAbstractTableModel):
    """The problems as a table: severity (icon and word), ID, object,
    message. The severity's colour is looked up when drawn, so it follows a
    theme change."""

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.rows: list[Problem] = []

    def set_rows(self, rows: list[Problem]) -> None:
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent: QModelIndex | None = None) -> int:  # noqa: N802 -- Qt API name
        return 0 if parent is not None and parent.isValid() else len(PROBLEM_COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):  # noqa: N802 -- Qt API name
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return PROBLEM_COLUMNS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        problem, column = self.rows[index.row()], index.column()
        word, icon_name, tone, rank = _SEVERITY.get(problem.severity, _SEVERITY["note"])
        if role == Qt.ItemDataRole.DisplayRole:
            return (word, problem.field, problem.obj, problem.shown)[column]
        if role == Qt.ItemDataRole.DecorationRole and column == 0:
            # A status's icon takes the status colour ("status.caution"), a note's its text colour.
            return icon(icon_name, tone.removesuffix(".text") if tone.startswith("status.") else tone)
        if role == Qt.ItemDataRole.ForegroundRole and column == 0:
            return QColor(TOKENS[tone])
        if role == Qt.ItemDataRole.FontRole and column == 1:
            return mono_font()
        if role == Qt.ItemDataRole.ToolTipRole:
            action = ("Double-click to open the 3D model editor" if _MODEL_MARK in problem.text
                      else "Double-click to go to where it is fixed")
            rule = problem.tip or "\n".join(explanation_lines(problem.text))  # a warning's rule (engine.findings)
            return f"{rule}\n\n{action}" if rule else action
        if role == SORT_ROLE:
            # Errors first; within a severity, as the scenario lists them.
            return (rank, index.row()) if column == 0 else (str(self.data(index)).lower(), index.row())
        return None


SORT_ROLE = Qt.ItemDataRole.UserRole + 1


class _SortProxy(QSortFilterProxyModel):
    def lessThan(self, left, right) -> bool:  # noqa: N802 -- Qt API name
        return left.data(SORT_ROLE) < right.data(SORT_ROLE)


class ProblemsTable(QTableView):
    """The problems; Ctrl+C copies the selected rows as TSV."""

    def keyPressEvent(self, event):  # noqa: N802 -- Qt API name
        if event.matches(QKeySequence.StandardKey.Copy):
            QApplication.clipboard().setText(self.selection_tsv())
            event.accept()
            return
        super().keyPressEvent(event)

    def selection_tsv(self) -> str:
        """The selected rows, in the order shown, under a line of headings."""
        rows = sorted({index.row() for index in self.selectionModel().selectedIndexes()})
        if not rows:
            return ""
        model = self.model()
        columns = range(model.columnCount())
        lines = ["\t".join(model.headerData(c, Qt.Orientation.Horizontal) for c in columns)]
        lines += ["\t".join(str(model.index(row, c).data()) for c in columns) for row in rows]
        return "\n".join(lines) + "\n"


_NO_PROBLEMS = ("No problems", "The scenario is valid: nothing to fix.")
_NO_SCENARIO = ("No scenario is open", "Problems lists what to fix in the open scenario. Open one on Home.")


class ProblemsWidget(QWidget):
    """The scenario's validation error and plausibility warnings: the
    Problems panel at the bottom of the window (UI overhaul M2b)."""

    activated = Signal(str)  # a problem was activated (its text): show where to fix it
    count_changed = Signal(int)
    counts_changed = Signal(int, int)  # errors, warnings

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        # The empty state: no problem in the open scenario, or no scenario open at all (UI audit UI-24).
        self.empty_label = EmptyState(*_NO_PROBLEMS)
        self._scenario_open = True
        self.model = ProblemsModel(self)
        self.proxy = _SortProxy(self)
        self.proxy.setSourceModel(self.model)
        self.table = ProblemsTable()
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(0, Qt.SortOrder.AscendingOrder)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setWordWrap(False)
        self.table.setTabKeyNavigation(False)  # Tab leaves the table; the arrows move in it
        self.table.verticalHeader().setVisible(False)
        # The DataTable look (UI audit B9): headings on the left, no grid lines, rows at ROW_HEIGHT, and no frame
        # of its own in the dock (no box in a box). The sort indicator and the severity icons stay.
        set_table_look(self.table, docked=True)
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.table.activated.connect(self._on_activated)
        layout.addWidget(self.empty_label, 1)
        layout.addWidget(self.table, 1)
        self.setFocusProxy(self.table)  # focusing the panel focuses its table
        self.problems: list[tuple[str, str]] = []
        self.set_problems([])

    def _on_activated(self, index) -> None:
        self.activated.emit(self.problem_at(index.row()).text)

    def problem_at(self, row: int) -> Problem:
        """The problem shown in row ``row`` (the table's order)."""
        return self.model.rows[self.proxy.mapToSource(self.proxy.index(row, 0)).row()]

    def index_of(self, problem: int) -> QModelIndex:
        """The table's index of ``problems[problem]`` (its first column)."""
        return self.proxy.mapFromSource(self.model.index(problem, 0))

    def row_text(self, row: int) -> str:
        """Row ``row`` in words: "Error: <message>"."""
        return f"{self.proxy.index(row, 0).data()}: {self.proxy.index(row, 3).data()}"

    def shown_rows(self) -> list[tuple[str, str, str, str]]:
        """The table as shown: (severity, ID, object, message) per row."""
        return [tuple(str(self.proxy.index(row, column).data()) for column in range(len(PROBLEM_COLUMNS)))
                for row in range(self.proxy.rowCount())]

    def set_scenario_open(self, is_open: bool) -> None:
        """Whether a scenario is open: with none, the panel says so instead
        of calling the scenario valid."""
        self._scenario_open = is_open
        self.empty_label.set_text(*(_NO_PROBLEMS if is_open else _NO_SCENARIO))

    def set_problems(self, problems: list[tuple[str, ...]], spacecraft: Sequence[str] = (),
                     stations: Sequence[str] = ()) -> None:
        """``problems``: ``(severity, text)``, ``(severity, text, shown
        text)`` or ``(severity, text, shown text, tooltip, object)``,
        severity "error" or "warning". ``text`` is the message as raised,
        which says where it is fixed; the table shows the shown text.
        ``spacecraft`` and ``stations`` name the objects a message can be about.
        A warning takes its level from its rule (``engine.findings.level``):
        results affected, warning or note. The counts leave the notes out
        (audit 2026-12 HF-12)."""
        self.problems = [(problem[0], problem[1]) for problem in problems]
        rows = [problem_row(warning_level(problem[1]) if problem[0] == "warning" else problem[0], problem[1],
                            problem[2] if len(problem) > 2 else problem[1], spacecraft, stations, *problem[3:5])
                for problem in problems]
        self.model.set_rows(rows)
        if rows:
            self.table.resizeColumnToContents(0)
            for column in (1, 2):
                self.table.setColumnWidth(column, min(self.table.sizeHintForColumn(column) + SPACE["lg"],
                                                      SPACE["xxl"] * 8))
        self.empty_label.setVisible(not rows)
        self.table.setVisible(bool(rows))
        errors = sum(1 for problem in rows if problem.severity == "error")
        warnings = sum(1 for problem in rows if problem.severity in ("results", "warning"))
        self.count_changed.emit(errors + warnings)
        self.counts_changed.emit(errors, warnings)


_MODEL_MARK = "3D model"  # in every 3D model problem (engine.scenario_checks)


def model_problem_spacecraft(text: str, names: list[str]) -> str | None:
    """The spacecraft whose 3D model problem ``text`` is about, or None when
    it is not about a 3D model (see :mod:`problem_location`)."""
    location = locate(text, names)
    if location is not None and location.area == SPACECRAFT and location.field == "model":
        return location.name
    return None



# -- Log ----------------------------------------------------------------------

LOG_LEVELS = (("Info and above", logging.INFO), ("Warnings and errors", logging.WARNING),
              ("Errors only", logging.ERROR), ("Everything", logging.DEBUG))
MAX_LOG_RECORDS = 5000  # [-] records kept for the view (the log file keeps everything)


class _LogBridge(QObject):
    """Carries records from any thread to the GUI thread (a queued signal)."""

    record = Signal(object)


class _ViewHandler(logging.Handler):
    def __init__(self, bridge: _LogBridge) -> None:
        super().__init__(level=logging.INFO)
        self._bridge = bridge

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = record.getMessage()
            if record.exc_info and record.exc_info[0] is not None:
                message += "\n" + logging.Formatter().formatException(record.exc_info)
            self._bridge.record.emit((record.created, record.levelno, record.name, message))
        except RuntimeError:  # the view is gone
            pass
        except Exception:  # noqa: BLE001 -- logging must never raise into the caller
            self.handleError(record)


class LogViewWidget(QWidget):
    """The session's log, filterable by level and text. Records reach it
    through :func:`install_log_view`; the log file keeps everything."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.level_combo = ComboBox()  # ignores the mouse wheel unless focused, like every combo here
        for label, level in LOG_LEVELS:
            self.level_combo.addItem(label, level)
        self.level_combo.setToolTip("Which records to show")
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("Filter (text in the message or the source)")
        self.filter_edit.setClearButtonEnabled(True)
        self.open_file_button = QPushButton("Open log file")
        self.open_file_button.setToolTip("The full log, with debug records and every traceback")
        self.open_file_button.clicked.connect(self.open_log_file)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setToolTip("Copy the selected text, or every record shown")
        self.copy_button.clicked.connect(self.copy)
        row.addWidget(QLabel("Show:"))
        row.addWidget(self.level_combo)
        row.addWidget(self.filter_edit, 1)
        row.addWidget(self.copy_button)
        row.addWidget(self.open_file_button)
        layout.addLayout(row)
        self.text = QPlainTextEdit()
        self.text.setTabChangesFocus(True)  # Tab leaves it (M9)
        self.text.setReadOnly(True)
        self.text.setObjectName("logText")
        self.text.setFont(mono_font())
        self.text.setPlaceholderText("Nothing logged yet in this session.")
        layout.addWidget(self.text, 1)
        self.records: deque[tuple[float, int, str, str]] = deque(maxlen=MAX_LOG_RECORDS)
        self.level_combo.currentIndexChanged.connect(self._render)
        self.filter_edit.textChanged.connect(self._render)
        self.bridge = _LogBridge(self)
        self.bridge.record.connect(self.add_record)
        self._update_file_button()

    def _matches(self, record: tuple[float, int, str, str]) -> bool:
        _created, level, name, message = record
        if level < self.level_combo.currentData():
            return False
        needle = self.filter_edit.text().strip().lower()
        return not needle or needle in message.lower() or needle in name.lower()

    @staticmethod
    def _line(record: tuple[float, int, str, str]) -> str:
        created, level, name, message = record
        return f"{time.strftime('%H:%M:%S', time.localtime(created))}  {logging.getLevelName(level):<7}  " \
               f"{name}: {message}"

    def add_record(self, record: tuple[float, int, str, str]) -> None:
        self.records.append(record)
        if self._matches(record):
            self.text.appendPlainText(self._line(record))

    def _render(self) -> None:
        self.text.setPlainText("\n".join(self._line(r) for r in self.records if self._matches(r)))
        self.text.moveCursor(self.text.textCursor().MoveOperation.End)

    def copy(self) -> None:
        """The selection, or every record shown, to the clipboard."""
        selected = self.text.textCursor().selectedText().replace("\u2029", "\n")
        QGuiApplication.clipboard().setText(selected or self.text.toPlainText())

    def show_errors(self) -> None:
        """Filter to warnings and errors and scroll to the last one."""
        self.level_combo.setCurrentIndex(self.level_combo.findData(logging.WARNING))
        self.filter_edit.clear()
        self._render()

    def _update_file_button(self) -> None:
        from .. import logging_setup

        path = logging_setup.get_log_file_path()
        self.open_file_button.setEnabled(path is not None)
        self.open_file_button.setToolTip(str(path) if path else "Not logging to a file in this session")

    def open_log_file(self) -> None:
        from .. import logging_setup

        path = logging_setup.get_log_file_path()
        if path is not None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def install_log_view(view: LogViewWidget) -> logging.Handler:
    """Send the root logger's records (INFO and above) to ``view`` until it
    is destroyed."""
    handler = _ViewHandler(view.bridge)
    root = logging.getLogger()
    root.addHandler(handler)
    view.destroyed.connect(lambda *_args: root.removeHandler(handler))
    return handler
