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

"""Small reusable input widgets shared by the GUI's editor dialogs.

:class:`PreciseDoubleSpinBox` exists because a plain ``QDoubleSpinBox``
silently ROUNDS every value to its display ``decimals()`` the moment the
value is set -- so merely opening an editor on an existing scenario and
clicking OK, with zero edits, rewrote its data. Found by round-tripping
every bundled template through every editor dialog: e.g. template 13's
0.00667 kg*m^2 CubeSat inertia came back as 0.007 (a 5% change), and a
2-hour duration of 0.08333 days came back as 0.0833.

A second, smaller version of the same bug: values used to be kept to 10
decimal places, which still rounded a magnetometer's 1.18e-9 T noise to
1.2e-9 T (found applying a catalog preset). Values are now kept exactly
and displayed as their shortest exact text.

A third: a value outside a box's range (one from a file) was silently
clamped to the range. Every spin box here now keeps it
(:class:`_KeepsOutOfRange`): it shows the nearest allowed value, but
``value()`` returns the file's until the box is changed, and
:func:`out_of_range_boxes` finds such boxes so the editor can say so.
"""

from __future__ import annotations

import inspect
import math
import re
import weakref
from dataclasses import dataclass
from decimal import Decimal

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QPainter, QPalette, QValidator, QWindow
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QBoxLayout,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionComboBox,
    QStylePainter,
    QTabBar,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import createdByPython, invalidate, isValid

from .native_numbers import is_number, number
from .theme import FIELD_WIDTH, GROUP_TITLE_HEIGHT, LABEL_COLUMN_MAX_PX, RADIUS, ROW_HEIGHT, SPACE, TOKENS, set_role

# The flags of a window of its own: a title bar with the system menu,
# minimise, maximise and close (the 3D model editor, the viewers).
WINDOW_FLAGS = (Qt.WindowType.Window | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowSystemMenuHint
                | Qt.WindowType.WindowMinMaxButtonsHint | Qt.WindowType.WindowCloseButtonHint)


def make_window(widget: QWidget) -> QWidget:
    """``widget`` as a window of its own (:data:`WINDOW_FLAGS`), still
    owned by its parent, which closes it; returns it. Show it with
    :func:`show_window`. It does not keep the application running once
    the main window has closed."""
    widget.setWindowFlags(WINDOW_FLAGS)
    widget.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, False)
    return widget


def show_window(widget: QWidget) -> None:
    """Show ``widget`` as a window of its own, in front: not modal, and
    not attached to the window that opened it (a window manager moves a
    modal dialog with its parent, and keeps a transient one above it).
    Opened from inside a modal dialog it stays that dialog's transient
    window, the one kind a modal dialog leaves usable."""
    widget.setWindowModality(Qt.WindowModality.NonModal)
    if not widget.isVisible() and QApplication.activeModalWidget() is None:
        widget.winId()  # the native window, so that its transient parent can be cleared before it shows
        handle = widget.windowHandle()
        if handle is not None and not isinstance(handle, QWindow):
            # A stale wrapper at the native window's address (see read_layout_item): drop it and ask again.
            invalidate(handle)
            handle = widget.windowHandle()
        if isinstance(handle, QWindow):
            handle.setTransientParent(None)
    if widget.isMinimized():
        widget.showNormal()
    widget.show()
    widget.raise_()
    widget.activateWindow()


# Qt rounds every value to decimals() as it is set. 40 decimal places
# keep a double's full 17 significant digits for magnitudes down to
# ~1e-23 -- far smaller than any physical value these editors hold
# (nanotesla-level noise is ~1e-9).
_STORAGE_DECIMALS = 40

# Text that is a valid PREFIX of a number while the user is still typing.
_PARTIAL_NUMBERS = {"", "-", "+", ".", "-.", "+."}

# A comma between one to three digits (not a lone 0) and exactly three
# more: "6,928" is 6928 with an English thousands separator and 6.928 with
# a German decimal comma, a factor of 1000 apart (audit 2026-12, HF-04).
_AMBIGUOUS_COMMA = re.compile(r"[+-]?[1-9][0-9]{0,2},[0-9]{3}")


@dataclass(frozen=True)
class _Typed:
    """What a box's text reads as (:meth:`_KeepsOutOfRange._sms_read`)."""

    value: float | int | None = None  # the number in the field's unit, or None
    text: str = ""  # the text to show while it is held
    unit: bool = False  # the text has a unit of its own ("12 mm")
    problem: str | None = None  # why the text is not taken
    still_typing: bool = False  # the unit can still become one the field takes
    partial: bool = False  # the number is not complete yet ("-", "1e")


class _IgnoreWheel:
    """The mouse wheel never changes this widget's value (real user
    feedback: scrolling a form changed whichever value passed under the
    pointer -- "that's annoying"). The ignored event goes on to the
    parent, so the surrounding page scrolls instead. Values still change
    by typing, the arrow buttons and the keyboard.

    Per-class rather than an app-wide event filter: a Python filter on
    the whole application is called for every event on every object, and
    PySide crashed doing that for objects Qt creates internally."""

    def wheelEvent(self, event):  # noqa: N802 -- Qt API name
        event.ignore()


class _KeepsOutOfRange:
    """A value set outside the box's range is kept, not clamped: the box
    shows the nearest allowed value, :meth:`value` returns the one set
    until the box is changed (typed, stepped) or set again, and
    :meth:`out_of_range_value` says which value it holds. A range set
    later that takes the value shows it. (docs/ux-audit.md: values from a
    file are never changed silently.)

    A typed value is never changed silently either (audit 2026-12, HF-03
    and HF-04). Qt keeps the last text that was in range, so "197.59" typed
    into a 0 to 180 field became 19, the last prefix in range. Now a typed
    number outside the range is kept as typed: the box shows it, holds it
    and marks the field as an error. A typed "6,928" (6928 or 6.928?) is not
    read at all: the box shows the text, keeps the value it had before the
    edit and marks the field as an error. :meth:`typed_problem` gives the
    message, and :func:`typed_problem_boxes` finds such boxes, so the
    Scenario Editor lists them in Problems as errors (Run stays off).

    A unit typed after the number is read too (model editor review
    2026-12, ME-01): "12 mm" in a field in m is 0.012 m, "1 rad" in a field
    in ° is 57.3°. The field then shows the value in its own unit (HF-14).
    A unit the field cannot take ("12 kg" in a length, "12 qq") is never
    dropped: the box shows the text, keeps the value it had before the edit
    and marks the field with a message that names the units it takes
    (``units.convert_typed``). While the text can still become a unit
    ("3 f" on the way to "3 ft") the mark waits for the end of the edit."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._sms_typed = None  # (value held, text shown, message) while the typed text is not taken
        self._sms_marked = True  # the field shows the held text's message (not yet while a unit is typed)
        self._sms_hidden_suffix = None  # the suffix, while the box shows a held text with its own unit
        self._sms_editing = False
        self._sms_before = None  # the value when the edit started
        self.valueChanged.connect(self._sms_on_value_changed)
        self._sms_watching = True
        self.lineEdit().textEdited.connect(self._sms_on_text_edited)
        self.editingFinished.connect(self._sms_on_editing_finished)

    def setValue(self, value) -> None:  # noqa: N802 -- Qt API name
        kept = None
        if isinstance(value, (int, float)) and math.isfinite(value) and not (
                self.minimum() <= value <= self.maximum()):
            kept = value
        self._sms_drop_typed()
        self._sms_show_suffix()
        self._sms_setting = True
        try:
            super().setValue(value)
        finally:
            self._sms_setting = False
        self._sms_kept = kept
        if kept is not None and not getattr(self, "_sms_watching", False):
            self.valueChanged.connect(self._sms_on_value_changed)
            self._sms_watching = True

    def value(self):
        typed = getattr(self, "_sms_typed", None)
        if typed is not None:
            return typed[0]
        kept = getattr(self, "_sms_kept", None)
        return kept if kept is not None else super().value()

    def out_of_range_value(self):
        """The value this box holds outside its range, or None."""
        return getattr(self, "_sms_kept", None)

    def typed_problem(self) -> str | None:
        """Why the text typed in this box is not taken as it reads (out of
        range, or an ambiguous comma), or None."""
        typed = getattr(self, "_sms_typed", None)
        return typed[2] if typed is not None else None

    def _sms_on_value_changed(self, *_args) -> None:
        if not getattr(self, "_sms_setting", False):
            self._sms_kept = None  # changed in the box: what it shows is the value now
            self._sms_drop_typed()
            if not self._sms_editing:
                self._sms_show_suffix()  # stepped after a held text with a unit: the field's unit again

    def suffix(self) -> str:
        """The box's unit suffix, also while a held text with its own unit hides it."""
        hidden = getattr(self, "_sms_hidden_suffix", None)
        shown = super().suffix()
        return hidden if hidden is not None and not shown else shown

    def _sms_hide_suffix(self) -> None:
        """Show a held text that has its own unit ("12 kg") without the field's
        unit after it: Qt adds the suffix to the text of a value."""
        typed = getattr(self, "_sms_typed", None)
        if typed is not None and typed[3] and self._sms_hidden_suffix is None:
            suffix = super().suffix()
            self._sms_hidden_suffix = suffix
            super().setSuffix("")

    def _sms_show_suffix(self) -> None:
        """The hidden suffix back, unless a new one was set meanwhile."""
        if getattr(self, "_sms_hidden_suffix", None) is not None:
            if not super().suffix():
                super().setSuffix(self.suffix())
            self._sms_hidden_suffix = None

    def _sms_drop_typed(self) -> None:
        if getattr(self, "_sms_typed", None) is not None:
            from .feedback import clear_field_error

            self._sms_typed = None
            clear_field_error(self)

    def _sms_typed_text(self) -> str | None:
        """The text to show in place of a value while a typed problem is waiting."""
        typed = getattr(self, "_sms_typed", None)
        return typed[1] if typed is not None else None

    def textFromValue(self, value) -> str:  # noqa: N802 -- Qt override
        typed = self._sms_typed_text()
        return typed if typed is not None else super().textFromValue(value)

    def _sms_number_text(self, text: str) -> str:
        """``text`` without the box's prefix and suffix. Qt keeps the suffix
        after what is typed ("12 mm m"): only the suffix as it is, with its
        space, is taken off, so "12 km" in a field in m stays "12 km"."""
        text = text.strip()
        if self.prefix() and text.startswith(self.prefix()):
            text = text[len(self.prefix()):]
        suffix = self.suffix().rstrip()
        if suffix and text.endswith(suffix):
            text = text[:-len(suffix)]
        return text.strip()

    def _sms_read(self, text: str) -> _Typed:
        """What the text in the box reads as: a number, alone or with a unit
        converted to the field's own (ME-01), or why it is not taken."""
        from . import units

        text = self._sms_number_text(text)
        split = units.split_typed(text)
        if text in _PARTIAL_NUMBERS or (split is not None and split[0][-1] in "eE+-"):
            return _Typed(partial=True)
        if split is None:
            return _Typed()
        number, unit = split
        field_unit = self.suffix().strip()
        unit = "" if unit == field_unit else unit
        if _AMBIGUOUS_COMMA.fullmatch(number):
            whole, _, part = number.partition(",")
            return _Typed(text=text if unit else number, unit=bool(unit), problem=(
                f"{number} can be read as {whole}{part} or {whole}.{part}: type it without the comma, "
                "or with a point as the decimal sign"))
        if not unit:
            return self._sms_number(number)
        try:
            value = units.convert_typed(number, unit, field_unit)
        except units.UnitProblem as problem:
            return _Typed(text=text, unit=True, problem=str(problem), still_typing=problem.still_typing)
        return self._sms_whole(_Typed(value=value, text=text, unit=True))

    def _sms_number(self, number: str) -> _Typed:
        """A number typed without a unit. In a box of whole numbers, "1.5"
        may still get a unit ("1.5 min"): it waits, and is an error if the
        edit ends without one."""
        value = self._sms_parse(number)
        if value is None and isinstance(self, QSpinBox) and self._sms_parse_float(number) is not None:
            unit = self.suffix().strip()
            return _Typed(text=number, still_typing=True, problem=(
                f"{number} is not a whole number: this field takes whole numbers"
                + (f" of {unit}, or a number with another unit (\"1.5 min\")" if unit else "")))
        return _Typed(value=value, text=number)

    def _sms_parse_float(self, number: str):
        try:
            return float(number.replace(",", "."))
        except ValueError:
            return None

    def _sms_whole(self, typed: _Typed) -> _Typed:
        """``typed`` for a box of whole numbers: its converted value rounded,
        or refused when it is not a whole number ("1.5 min" is 90 s, "0.5 s" is not)."""
        if not isinstance(self, QSpinBox):
            return typed
        if abs(typed.value - round(typed.value)) > 1e-9 * max(1.0, abs(typed.value)):
            return _Typed(text=typed.text, unit=True, problem=(
                f"{typed.text} is {typed.value:g}{self.suffix()}: this field takes whole numbers only"))
        return _Typed(value=int(round(typed.value)), text=typed.text, unit=True)

    def _sms_parse(self, number: str):
        """The number ``number`` reads as, or None."""
        try:
            value = int(number) if isinstance(self, QSpinBox) else float(number)
        except ValueError:
            return None
        return value if math.isfinite(value) else None

    def _sms_on_text_edited(self, text: str) -> None:
        if not self._sms_editing:
            self._sms_editing = True
            self._sms_before = self.value()
        typed = self._sms_read(text)
        if typed.partial:
            return  # still being typed: nothing to take yet
        if typed.problem is not None:
            self._sms_hold_typed(self._sms_before, typed.text, typed.problem, typed.unit, mark=not typed.still_typing)
            return
        value = typed.value
        if value is None:
            return
        if not self.minimum() <= value <= self.maximum():
            shown = f"{typed.text} ({value:g}{self.suffix()})" if typed.unit else typed.text
            message = f"{shown} is outside this field's range ({self.minimum():g} to {self.maximum():g})"
            self._sms_hold_typed(value, typed.text, message, typed.unit)
        elif self._sms_typed is not None:
            # Back in range: Qt says nothing when its last in-range value is this one.
            self._sms_drop_typed()
            self.valueChanged.emit(value)

    def _sms_hold_typed(self, value, text: str, message: str, unit: bool = False, mark: bool = True) -> None:
        """Hold ``value``, show ``text`` (with its own ``unit``) and mark the
        field with ``message`` (``mark``: now, else when the edit ends)."""
        from .feedback import show_field_error

        self._sms_kept = None
        self._sms_typed = (value, text, message, unit)
        self._sms_marked = mark
        if mark:
            show_field_error(self, message)
        self._sms_setting = True
        try:
            self.valueChanged.emit(value)  # the forms read value(): the value held
        finally:
            self._sms_setting = False

    def _sms_on_editing_finished(self) -> None:
        from .feedback import show_field_error

        self._sms_editing = False
        if self._sms_typed is None:
            # A converted value ("12 mm") is shown in the field's unit again ("0.012 m").
            if self._sms_hidden_suffix is not None:
                self._sms_show_suffix()
            elif self._sms_read(self.lineEdit().text()).unit:
                super().setSuffix(super().suffix())  # Qt writes the text again
        elif not self._sms_marked:
            self._sms_marked = True  # "3 f" left as it is: now it is an error
            show_field_error(self, self._sms_typed[2])

    def validate(self, text: str, pos: int):
        typed = self._sms_read(text)
        if typed.partial or typed.problem is not None:
            return QValidator.State.Intermediate, text, pos  # kept as typed and marked, not refused or cut
        if typed.value is None:
            return QValidator.State.Invalid, text, pos
        if not self.minimum() <= typed.value <= self.maximum():
            return QValidator.State.Intermediate, text, pos  # kept as typed and marked, not refused or cut
        return QValidator.State.Acceptable, text, pos  # also "12 mm": read by valueFromText

    def valueFromText(self, text: str):  # noqa: N802 -- Qt override
        typed = self._sms_read(text)
        if typed.value is not None and typed.unit:
            return typed.value
        return super().valueFromText(text)

    def keyPressEvent(self, event) -> None:  # noqa: N802 -- Qt override
        if self._sms_typed is not None and event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # Enter makes Qt emit its last value in range: not a change, the typed value stays held.
            self._sms_hide_suffix()
            self._sms_setting = True
            try:
                super().keyPressEvent(event)
            finally:
                self._sms_setting = False
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802 -- Qt override
        guard = self._sms_typed is not None
        if guard:
            self._sms_hide_suffix()
            self._sms_setting = True
        try:
            super().focusOutEvent(event)
        finally:
            if guard:
                self._sms_setting = False

    def setRange(self, minimum, maximum) -> None:  # noqa: N802 -- Qt API name
        super().setRange(minimum, maximum)
        self._sms_refit()

    def setMinimum(self, minimum) -> None:  # noqa: N802 -- Qt API name
        super().setMinimum(minimum)
        self._sms_refit()

    def setMaximum(self, maximum) -> None:  # noqa: N802 -- Qt API name
        super().setMaximum(maximum)
        self._sms_refit()

    def _sms_refit(self) -> None:
        kept = getattr(self, "_sms_kept", None)
        if kept is not None and self.minimum() <= kept <= self.maximum():
            self.setValue(kept)


def number_boxes(root: QWidget) -> list:
    """Every number field in ``root``, this app's own and the C++ ones."""
    return [box if isinstance(box, _KeepsOutOfRange) else number(box) for box in root.findChildren(QAbstractSpinBox)
            if isinstance(box, _KeepsOutOfRange) or is_number(box)]


def out_of_range_boxes(root: QWidget) -> list:
    """Every spin box in ``root`` holding a value outside its range."""
    return [box for box in number_boxes(root) if box.out_of_range_value() is not None]


def typed_problem_boxes(root: QWidget) -> list:
    """Every spin box in ``root`` whose typed text is not taken (out of
    range, or an ambiguous comma): see :meth:`_KeepsOutOfRange.typed_problem`."""
    return [box for box in number_boxes(root) if box.typed_problem() is not None]


class SpinBox(_IgnoreWheel, _KeepsOutOfRange, QSpinBox):
    """A QSpinBox the mouse wheel doesn't change."""


class DoubleSpinBox(_IgnoreWheel, _KeepsOutOfRange, QDoubleSpinBox):
    """A QDoubleSpinBox the mouse wheel doesn't change."""


class ComboBox(_IgnoreWheel, QComboBox):
    """A QComboBox the mouse wheel doesn't change (its open list still
    scrolls). An entry longer than the field (a field is at most
    :data:`CHOICE_FIELD_MAX_WIDTH_PX` wide, UI audit UI-26) ends in "…"
    instead of being cut; the open list shows it whole. Its size hint
    keeps that room beside the text (``SPACE["md"]``), so an entry the
    field was sized for is shown whole ("100 %" read "10…", UI audit B7)."""

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt API name
        hint = super().sizeHint()
        return QSize(hint.width() + SPACE["md"], hint.height())

    def paintEvent(self, _event) -> None:  # noqa: N802 -- Qt API name
        painter = QStylePainter(self)  # QComboBox.paintEvent, with the text elided
        painter.setPen(self.palette().color(QPalette.ColorRole.Text))
        option = QStyleOptionComboBox()
        self.initStyleOption(option)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, option)
        empty = self.placeholderText() or ("None" if self.count() == 0 else "")
        if self.currentIndex() < 0 and empty:  # nothing to choose: said, not an empty field (LK-14)
            option.palette.setBrush(QPalette.ColorRole.ButtonText, option.palette.placeholderText())
            option.currentText = empty
        field = self.style().subControlRect(QStyle.ComplexControl.CC_ComboBox, option,
                                            QStyle.SubControl.SC_ComboBoxEditField, self)
        room = field.width() - option.iconSize.width() * (not option.currentIcon.isNull()) - SPACE["md"]
        if self.fontMetrics().horizontalAdvance(option.currentText) > room:
            option.currentText = self.fontMetrics().elidedText(option.currentText, Qt.TextElideMode.ElideRight,
                                                               max(room, 0))
        painter.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, option)


class _TabBar(_IgnoreWheel, QTabBar):
    pass


class TabWidget(QTabWidget):
    """A QTabWidget whose tab bar the mouse wheel doesn't switch."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setTabBar(_TabBar(self))


class PreciseDoubleSpinBox(_IgnoreWheel, _KeepsOutOfRange, QDoubleSpinBox):
    """A ``QDoubleSpinBox`` that stores values at full precision.

    :meth:`setDecimals` sets the MINIMUM number of decimals shown (e.g.
    ``3`` shows ``500.000``) rather than the precision values are rounded
    to; a value with more significant decimals than that shows them, so
    what is displayed is always what will be saved. Always uses ``.`` as
    the decimal point (a typed ``,`` is accepted too), matching every
    other number this app prints, rather than following the system locale.
    A comma that could also be a thousands separator ("6,928") is not read
    (see :class:`_KeepsOutOfRange`).
    """

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._display_decimals = 2
        super().setDecimals(_STORAGE_DECIMALS)

    def setDecimals(self, prec: int) -> None:  # noqa: N802 -- Qt API name
        self._display_decimals = max(0, int(prec))
        self.update()  # re-render the current value with the new minimum

    def decimals(self) -> int:
        return self._display_decimals

    def textFromValue(self, value: float) -> str:  # noqa: N802 -- Qt override
        typed = self._sms_typed_text()
        if typed is not None:
            return typed  # what was typed, while it waits to be corrected
        # The shortest text that parses back to exactly this value, written
        # without an exponent (repr's "1.18e-09" -> "0.00000000118").
        text = format(Decimal(repr(float(value))), "f")
        whole, _, fraction = text.partition(".")
        fraction = fraction.rstrip("0").ljust(self._display_decimals, "0")
        return f"{whole}.{fraction}" if fraction else whole

    def _sms_parse(self, number: str):
        return super()._sms_parse(number.replace(",", "."))

    def fixup(self, text: str) -> str:
        return text  # Qt's would drop a comma as a thousands separator: "6,928" became 6928 (HF-04)

    def valueFromText(self, text: str) -> float:  # noqa: N802 -- Qt override
        value = self._sms_read(text).value
        return self.value() if value is None else value

    def validate(self, text: str, pos: int):
        # An ambiguous comma (HF-04), a unit the field cannot take (ME-01) or a
        # number out of range is kept as typed, and marked; it is never read.
        typed = self._sms_read(text)
        if typed.partial or typed.problem is not None:
            return QValidator.State.Intermediate, text, pos
        if typed.value is None:
            return QValidator.State.Invalid, text, pos
        if self.minimum() <= typed.value <= self.maximum():
            return QValidator.State.Acceptable, text, pos
        return QValidator.State.Intermediate, text, pos


def precise_spin(minimum: float, maximum: float, value: float = 0.0, *, decimals: int, step: float | None = None,
                 suffix: str = "") -> PreciseDoubleSpinBox:
    """A :class:`PreciseDoubleSpinBox` with its range, decimals, step (Qt's
    default when None), value and unit suffix (``units.suffix``: "deg" shows
    "°"), set in that order. The one factory of the forms' number fields
    (audit 2026-12 CQ-12); each form keeps its own default decimals."""
    from . import units

    box = PreciseDoubleSpinBox()
    box.setRange(minimum, maximum)
    box.setDecimals(decimals)
    if step is not None:
        box.setSingleStep(step)
    box.setValue(value)
    if suffix:
        box.setSuffix(units.suffix(suffix))
    return box


def exact_number_text(value: float) -> str:
    """Shortest text that parses back to exactly ``value`` (``repr``-based),
    minus a redundant trailing ``.0`` -- for numbers edited as free text
    (e.g. a comma-separated list), where ``f"{value:g}"`` keeps only 6
    significant digits and so silently changed the data on a round trip.
    """
    text = repr(float(value))
    return text[:-2] if text.endswith(".0") else text


# -- number fields with their unit (UI overhaul M4a) --------------------------------

NUMBER_FIELD_MAX_WIDTH_PX = FIELD_WIDTH["number"]  # [px] a number sits beside its label, not across the page
VECTOR_FIELD_MAX_WIDTH_PX = FIELD_WIDTH["vector"]  # [px] each number of a row of several (x, y, z)
VECTOR_FIELD_MIN_WIDTH_PX = FIELD_WIDTH["vector_min"]  # [px] what one of them shrinks to on a narrow page
CHOICE_FIELD_MAX_WIDTH_PX = FIELD_WIDTH["choice"]  # [px] a drop-down list: as wide as a long entry (UI-26)
NATIVE_FORM = "smsNativeForm"  # the name of a C++ page (cpp/controls/form.cpp)
ONE_LABEL_COLUMN = "sms_one_label_column"  # on a C++ page: its own grid lines up every label in it
FULL_LABEL = "sms_full_label"  # a label's text with its unit, kept when the unit moves into the field


def style_number(box: QAbstractSpinBox, unit: str | None = None,
                 max_width: int = NUMBER_FIELD_MAX_WIDTH_PX) -> QAbstractSpinBox:
    """Give a spin box the number field's look: right-aligned, tabular
    figures, at most ``max_width`` wide, and (with ``unit``) the unit as
    its suffix. Returns ``box``."""
    from . import units
    from .theme import numeric_font

    box.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    box.setFont(numeric_font())
    if box.maximumWidth() > max_width:
        box.setMaximumWidth(max_width)
    if unit is not None and hasattr(box, "setSuffix"):
        box.setSuffix(units.suffix(unit))
    return box


class NumberField(PreciseDoubleSpinBox):
    """A number and its unit: the value kept exactly (PreciseDoubleSpinBox),
    the unit as a suffix ("550.0 km"), right-aligned in tabular figures.
    ``cleanText()`` is the number alone."""

    def __init__(self, unit: str = "", minimum: float = 0.0, maximum: float = 1e12, decimals: int = 2,
                 step: float = 1.0, value: float = 0.0, parent: QWidget | None = None):
        super().__init__(parent)
        self.setRange(minimum, maximum)
        self.setDecimals(decimals)
        self.setSingleStep(step)
        self.setValue(value)
        style_number(self, unit)

    def set_unit(self, unit: str) -> None:
        style_number(self, unit)


# Forms are walked through QObjects only (widgets and layouts), never their
# QLayoutItems: Qt deletes an item without telling PySide6, whose wrapper
# for it can then be handed out for a new object at that address (on CI, a
# QMenu's new QAction came back as a QWidgetItem).
_DIRECT = Qt.FindChildOption.FindDirectChildrenOnly


def read_layout_item(layout: QLayout, read, *where):
    """``read(item)`` for ``layout``'s item at ``where`` (an index; a row and
    role of a QFormLayout; a row and column of a QGridLayout), or None when
    there is none. Read layout items only through this function.

    PySide keeps the wrapper of a layout item that is not a QObject (a
    ``QWidgetItem``, a spacer) for as long as its layout's wrapper lives,
    and it is not told when Qt deletes the item. The wrapper then stays
    registered at a freed address, and a later object at that address gets
    it: ``windowHandle()`` returned a ``QWidgetItem`` in place of the new
    ``QWindow`` (2.13.0, Windows CI). The wrapper is released here once
    ``read`` has returned, so no wrapper outlives its read."""
    if len(where) == 2 and isinstance(layout, QGridLayout):
        item = layout.itemAtPosition(*where)
    else:
        item = layout.itemAt(*where)
    if item is None:
        return None
    try:
        return read(item)
    finally:
        release_layout_item(item)


def release_layout_item(item) -> None:
    """Unregister the wrapper of a layout item that Qt owns (see
    :func:`read_layout_item`). A nested layout is a QObject, which PySide
    follows itself, and an item made in Python (a FlowLayout keeps its
    own) stays as it is."""
    if not isinstance(item, QObject) and isValid(item) and not createdByPython(item):
        invalidate(item)


def layout_item_widget(layout: QLayout, *where) -> QWidget | None:
    """The widget of ``layout``'s item at ``where`` (see
    :func:`read_layout_item`), or None."""
    return read_layout_item(layout, lambda item: item.widget(), *where)


def layout_item_widgets(layout: QLayout) -> list:
    """The widget of each of ``layout``'s items, in order; None for an item
    that holds none (a spacer, a nested layout)."""
    return [layout_item_widget(layout, index) for index in range(layout.count())]


def layout_widgets(layout: QLayout) -> list:
    """The widgets ``layout`` holds, its nested layouts' too."""
    parent = layout.parentWidget()
    widgets = [w for w in parent.findChildren(QWidget, options=_DIRECT) if layout.indexOf(w) >= 0] if parent else []
    for nested in layout.findChildren(QLayout, options=_DIRECT):
        widgets += layout_widgets(nested)
    return widgets


def least_size_changed(widget: QWidget) -> None:
    """``widget`` showed or hid a part of itself, so its least size may
    have changed: its layout and its parents' layouts drop the sizes they
    keep, up to the first parent that is shown, which then lays out again.

    Qt does neither for a widget on a hidden page (an area that is not
    shown, a tab that is not current). A part shown there does not count
    in the page's least size, and ``updateGeometry()`` from a hidden widget
    does nothing, until some other change lays the window out again. The
    Timeline's "Thermal limits" filter (its page 1039 px instead of 923 px
    wide, Linux) so reached the window at a random moment, and only then
    the Inspector beside Run › Thermal became narrower (docs/DECISIONS.md,
    "Run › Thermal on Windows CI", 2.22.0)."""
    current = widget
    while current is not None:
        layout = current.layout()
        if layout is not None:
            _drop_kept_sizes(layout)
        current.updateGeometry()  # its parent's layout item forgets its sizes, hidden or not
        if current.isVisible() or current.isWindow():
            return
        current = current.parentWidget()


def _drop_kept_sizes(layout: QLayout) -> None:
    """``layout`` and its nested layouts forget the sizes they keep
    (``QLayout.invalidate()`` drops only the layout's own: a row of
    filters in it kept its old width)."""
    for index in range(layout.count()):
        nested = read_layout_item(layout, lambda item: item.layout(), index)
        if nested is not None:
            _drop_kept_sizes(nested)
    layout.invalidate()


def form_rows(form: QFormLayout) -> dict:
    """``{row: {role: widget or layout}}`` of ``form``'s rows."""
    rows: dict = {}
    parent = form.parentWidget()
    for widget in parent.findChildren(QWidget, options=_DIRECT) if parent else []:
        row, role = form.getWidgetPosition(widget)
        if row >= 0:
            rows.setdefault(row, {})[role] = widget
    for nested in form.findChildren(QLayout, options=_DIRECT):
        row, role = form.getLayoutPosition(nested)
        if row >= 0:
            rows.setdefault(row, {})[role] = nested
    return rows


def _number_boxes(field) -> list:
    """The spin boxes a form row's field is or holds."""
    if isinstance(field, QAbstractSpinBox):
        return [field]
    if isinstance(field, QWidget):
        return field.findChildren(QAbstractSpinBox)
    if field is not None:  # a layout: the boxes of its widgets
        return [box for widget in layout_widgets(field) for box in _number_boxes(widget)]
    return []


def units_into_fields(root: QWidget) -> None:
    """Every form under ``root``: a row labelled "Name [unit]" whose field
    holds numbers gets the unit as those fields' suffix and the label
    "Name"; its number fields get the number field's look. A label with
    an unknown bracket, or a row without a number, is left as it is; a
    box that already has a suffix keeps it. A row too wide for the form
    wraps its field under its label."""
    from . import units

    for form in _made_here(root, QFormLayout):
        # A row too wide for the page puts its field under its label instead
        # of making the page scroll sideways (the Power page at 1280 px).
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        for _row, roles in sorted(form_rows(form).items()):
            field = roles.get(QFormLayout.ItemRole.FieldRole)
            boxes = _number_boxes(field)
            if not boxes:
                continue
            label = roles.get(QFormLayout.ItemRole.LabelRole)
            unit = None
            if isinstance(label, QLabel):
                text, unit = units.split_label(label.text())
                if unit is not None:
                    # Messages still name the field with its unit ("Dry mass
                    # [kg] must be ..."): feedback.row_label reads this.
                    label.setProperty(FULL_LABEL, label.text())
                    label.setText(text)
            style_row_numbers(boxes, unit)


def style_row_numbers(boxes: list, unit: str | None = None) -> None:
    """Gives the number fields of one form row their look, their ``unit``
    and the width of one field or of several side by side."""
    width = NUMBER_FIELD_MAX_WIDTH_PX if len(boxes) == 1 else VECTOR_FIELD_MAX_WIDTH_PX
    for box in boxes:
        style_number(box, unit if unit is not None and not box.suffix() else None, width)
        if len(boxes) > 1:  # several in a row may shrink below their widest value's width
            box.setMinimumWidth(min(box.minimumSizeHint().width(), VECTOR_FIELD_MIN_WIDTH_PX))


NO_MAXIMUM = 16777215  # [px] Qt's QWIDGETSIZE_MAX, which PySide6 does not export


# -- optional groups (UI overhaul M4a) --------------------------------------------

def _set_collapsed(group: QGroupBox, collapsed: bool) -> None:
    if collapsed:
        hidden = [child for child in group.findChildren(QWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)
                  if not child.isWindow() and not child.isHidden()]
        for child in hidden:
            child.hide()
        group._sms_collapsed = hidden
        group.setMaximumHeight(GROUP_TITLE_HEIGHT)  # Qt counts a title twice, in the margin and in the least height
    else:
        for child in getattr(group, "_sms_collapsed", []):
            child.show()
        group._sms_collapsed = []
        group.setMaximumHeight(NO_MAXIMUM)


def collapse_optional_groups(root: QWidget) -> None:
    """Every checkable group under ``root`` shows only its title while it is
    unticked, instead of every field greyed out at full size; ticked again,
    what it showed comes back."""
    for group in [*([root] if isinstance(root, QGroupBox) else []), *_made_here(root, QGroupBox)]:
        if not group.isCheckable() or getattr(group, "_sms_collapses", False):
            continue
        group._sms_collapses = True
        group.toggled.connect(lambda on, box=group: _set_collapsed(box, not on))
        if not group.isChecked():
            _set_collapsed(group, True)


def _made_here(root: QWidget, kind: type) -> list:
    """``root``'s children of ``kind`` but those of the C++ pages under it
    (``gui.native_pages``), which come finished."""
    children = root.findChildren(kind)
    pages = [page for page in root.findChildren(QWidget, NATIVE_FORM) if page.property(ONE_LABEL_COLUMN)]
    theirs = {id(child) for page in pages for child in page.findChildren(kind)}
    return [child for child in children if id(child) not in theirs]


def finish_form(root: QWidget) -> None:
    """The form rules of M4a and of the UI audit's B6 for everything under
    ``root``: units as the fields' suffixes (:func:`units_into_fields`),
    optional groups that collapse when off (:func:`collapse_optional_groups`),
    fields at their widths and buttons at their own (:func:`limit_field_widths`),
    and one label column for every form under ``root`` (:class:`FormGrid`)."""
    units_into_fields(root)
    collapse_optional_groups(root)
    limit_field_widths(root)
    FormGrid.of(root)


# -- field widths and the form grid (UI audit UI-26) ------------------------------

def _in_item_view(widget: QWidget, root: QWidget) -> bool:
    """Whether ``widget`` is an item view's editor or part of a spin box or
    combo box (its line edit), not a field of the form."""
    parent = widget.parentWidget()
    while parent is not None and parent is not root:
        if isinstance(parent, (QAbstractItemView, QAbstractSpinBox, QComboBox)):
            return True
        parent = parent.parentWidget()
    return False


def _holding_layout(widget: QWidget) -> QLayout | None:
    """The layout that holds ``widget``: its parent's layout or one nested in it."""
    parent = widget.parentWidget()
    layout = parent.layout() if parent is not None else None
    if layout is None:
        return None
    pending = [layout]
    while pending:
        current = pending.pop()
        if current.indexOf(widget) >= 0:
            return current
        pending += current.findChildren(QLayout, options=_DIRECT)
    return None


def limit_field_widths(root: QWidget) -> None:
    """Every field under ``root`` at its width (UI audit UI-26): a drop-down
    list at most :data:`CHOICE_FIELD_MAX_WIDTH_PX`, a number at most
    :data:`NUMBER_FIELD_MAX_WIDTH_PX` (a row of several keeps its own,
    smaller limit), and a button alone in a row of a form or a column at
    its own width, at the left, never stretched across the page."""
    for combo in _made_here(root, QComboBox):
        if not _in_item_view(combo, root) and combo.maximumWidth() > CHOICE_FIELD_MAX_WIDTH_PX:
            combo.setMaximumWidth(CHOICE_FIELD_MAX_WIDTH_PX)
    for box in _made_here(root, QAbstractSpinBox):
        if not _in_item_view(box, root) and box.maximumWidth() > NUMBER_FIELD_MAX_WIDTH_PX:
            box.setMaximumWidth(NUMBER_FIELD_MAX_WIDTH_PX)
    for button in _made_here(root, QPushButton):
        if _in_item_view(button, root) or isinstance(button.parentWidget(), QDialogButtonBox):
            continue
        layout = _holding_layout(button)
        column = isinstance(layout, QBoxLayout) and layout.direction() in (QBoxLayout.Direction.TopToBottom,
                                                                           QBoxLayout.Direction.BottomToTop)
        if isinstance(layout, QFormLayout) or column:
            button.setSizePolicy(QSizePolicy.Policy.Maximum, button.sizePolicy().verticalPolicy())
            if column:
                layout.setAlignment(button, Qt.AlignmentFlag.AlignLeft)


def _shown_in(widget: QWidget, root: QWidget) -> bool:
    return widget is root or (widget.isVisible() and root.isAncestorOf(widget))


def grid_forms(root: QWidget) -> list:
    """The forms under ``root`` that share its label column: every shown
    :class:`QFormLayout`, but one inside another form's field (its rows are
    a part of that field)."""
    forms = [form for form in _made_here(root, QFormLayout)
             if form.parentWidget() is not None and _shown_in(form.parentWidget(), root)]
    fields = set()
    for form in forms:
        for roles in form_rows(form).values():
            field = roles.get(QFormLayout.ItemRole.FieldRole)
            if isinstance(field, QWidget):
                fields.add(id(field))
    top = []
    for form in forms:
        widget, nested = form.parentWidget(), False
        while widget is not None and widget is not root:
            if id(widget) in fields:
                nested = True
                break
            widget = widget.parentWidget()
        if not nested:
            top.append(form)
    return top


def _other_label_widgets(form: QFormLayout) -> list:
    """``form``'s shown widgets in the label column that are no label (the
    orbit's "True anomaly / Mean anomaly" choice): the grid cannot widen
    them, so the column is at least as wide as they need. Hidden by a
    longer label elsewhere on the page until the spacecraft form was cut
    by subject (W0-1), and the Orbit page then had its fields at two x."""
    others = []
    for roles in form_rows(form).values():
        widget = roles.get(QFormLayout.ItemRole.LabelRole)
        if isinstance(widget, QWidget) and not isinstance(widget, (QLabel, QCheckBox)) and not widget.isHidden():
            others.append(widget)
    return others


def grid_labels(form: QFormLayout) -> list:
    """``form``'s shown row labels: the labels and the check boxes (a
    parameter's "include" box) in its label column."""
    labels = []
    for roles in form_rows(form).values():
        label = roles.get(QFormLayout.ItemRole.LabelRole)
        if isinstance(label, (QLabel, QCheckBox)) and not label.isHidden():
            labels.append(label)
    return labels


class FormGrid(QObject):
    """One label column for every form on a page (UI audit UI-26): the
    fields of all the forms under ``root`` start at one x, whatever group
    or section a form sits in (forms side by side each keep their own
    column, :meth:`columns`). The column is as wide as the page's longest
    label needs; each form's labels are widened to reach it. It follows
    the page: a section built, a group opened or a row shown lines up again
    (on the next turn of the event loop, after the layouts have settled).
    :meth:`of` gives a page its grid once."""

    def __init__(self, root: QWidget) -> None:
        super().__init__(root)
        self.root = root
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.align)
        self._mark = f"sms_form_grid_{id(self)}"  # set on each widget this grid watches
        self._watch(root)

    @classmethod
    def of(cls, root: QWidget) -> FormGrid:
        grid = root.findChild(FormGrid, options=_DIRECT)
        return grid if grid is not None else cls(root)

    def _watch(self, widget: QWidget) -> None:
        if not widget.property(self._mark):
            widget.setProperty(self._mark, True)
            widget.installEventFilter(self)

    def eventFilter(self, _watched, event):  # noqa: N802 -- Qt API name
        if event.type() in (QEvent.Type.Show, QEvent.Type.Resize, QEvent.Type.LayoutRequest):
            self._timer.start()
        return False

    @staticmethod
    def _natural(label: QWidget) -> int:
        """[px] the width ``label`` needs on one line; a text label's at most
        the label column's limit (``theme.LABEL_COLUMN_MAX_PX``: it wraps)."""
        if not isinstance(label, QLabel):
            return label.sizeHint().width()
        return min(label.fontMetrics().horizontalAdvance(label.text()) + 2 * label.margin() + 1, LABEL_COLUMN_MAX_PX)

    def column_x(self, forms: list | None = None) -> int | None:
        """[px] where the fields of ``forms`` (default: every form under
        ``root``) start, in ``root``'s coordinates; None without a shown
        form row."""
        needed = None
        for form in grid_forms(self.root) if forms is None else forms:
            labels = grid_labels(form)
            if not labels:
                continue
            left = _form_left(form, self.root)
            widest = max(self._natural(label) for label in [*labels, *_other_label_widgets(form)])
            x = left + widest + max(form.horizontalSpacing(), 0)
            needed = x if needed is None else max(needed, x)
        return needed

    def columns(self, forms: list) -> list[list]:
        """``forms`` in groups that share one label column: forms whose
        widths overlap, one above the other. Forms side by side (a dialog's
        two columns of groups) line up each in its own column: one column
        for both widened the left column's labels to the right column's
        x, and the dialog grew wider than the screen (audit 2026-12 VC-02)."""
        spans = []
        for form in forms:
            left = _form_left(form, self.root)
            spans.append((left, left + form.contentsRect().width(), form))
        spans.sort(key=lambda span: span[0])
        groups: list[list] = []
        right = None
        for left, end, form in spans:
            if right is None or left >= right:
                groups.append([form])
                right = end
            else:
                groups[-1].append(form)
                right = max(right, end)
        return groups

    def outer(self) -> bool:
        """Whether no widget above ``root`` has a grid of its own: a grid
        inside another's page (a widget that finished its own form) leaves
        the line-up to the page's."""
        widget = self.root.parentWidget()
        while widget is not None:
            if widget.property(ONE_LABEL_COLUMN) or widget.findChild(FormGrid, options=_DIRECT) is not None:
                return False
            widget = widget.parentWidget()
        return True

    def align(self) -> None:
        """Widen each form's labels so that its fields start at the page's one x."""
        if not self.root.isVisible() or not self.outer():
            return
        forms = grid_forms(self.root)
        for form in forms:
            self._watch(form.parentWidget())
        for group in self.columns(forms):
            self._align_column(group)

    def _align_column(self, forms: list) -> None:
        """Widen the labels of ``forms`` so that their fields start at one x."""
        column = self.column_x(forms)
        if column is None:
            return
        for form in forms:
            width = max(column - _form_left(form, self.root) - max(form.horizontalSpacing(), 0), 0)
            for label in grid_labels(form):
                # A label longer than the column wraps onto a second line.
                if (isinstance(label, QLabel) and not label.wordWrap()
                        and label.fontMetrics().horizontalAdvance(label.text()) > width):
                    label.setWordWrap(True)
                if label.minimumWidth() != width or label.maximumWidth() != width:
                    label.setFixedWidth(width)


def _form_left(form: QFormLayout, root: QWidget) -> int:
    """[px] the left edge of ``form``'s label column, in ``root``'s coordinates."""
    rect = form.contentsRect()
    return form.parentWidget().mapTo(root, QPoint(rect.x(), rect.y())).x()


def set_off_reason(widget: QWidget, enabled: bool, reason: str) -> None:
    """Enable or disable ``widget``; while it is off its tooltip says why
    and what turns it on (``reason``), before its own tooltip (UI audit
    UI-42). On again, it shows its own tooltip alone."""
    if widget.property("sms_own_tip") is None:
        widget.setProperty("sms_own_tip", widget.toolTip())
    own = widget.property("sms_own_tip") or ""
    widget.setEnabled(enabled)
    widget.setToolTip(own if enabled else (f"{reason}\n\n{own}" if own else reason))


def own_tooltip(widget: QWidget, tip: str) -> None:
    """Set the tooltip ``widget`` shows while it is on (see :func:`set_off_reason`)."""
    widget.setProperty("sms_own_tip", tip)
    if widget.isEnabled():
        widget.setToolTip(tip)


def flow_row(*widgets: QWidget, spacing: int = 6) -> QWidget:
    """``widgets`` side by side, wrapping onto the next line when the page is
    narrower than the row (a row of buttons or boxes that once made a page
    scroll sideways). ``spacing`` in px."""
    from .flow_layout import FlowLayout

    holder = QWidget()
    flow = FlowLayout(holder, spacing=spacing)
    for widget in widgets:
        flow.addWidget(widget)
    return holder


# -- controls for commands (UI audit UI-11) ----------------------------------------------------

class ActionButton(QPushButton):
    """A framed push button for a command of the window's registry
    (``action``): its text (or ``text``), tooltip (the shortcut in it),
    enabled and checked state follow the action, and a click triggers it.
    A secondary button: the one accent of a view is its primary action.
    ``defaultAction()`` gives the action, as a tool button's does."""

    def __init__(self, action: QAction, text: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._action = action
        self._text = text
        self.clicked.connect(self._on_clicked)
        action.changed.connect(self._follow)
        self._follow()

    def defaultAction(self) -> QAction:  # noqa: N802 -- as QToolButton's
        return self._action

    def _follow(self) -> None:
        action = self._action
        if not isValid(action) or not isValid(self):
            return  # the window is closing: the action went first
        self.setText(self._text if self._text is not None else action.text())
        self.setToolTip(action.toolTip())
        self.setAccessibleName(action.text().replace("&", ""))
        self.setEnabled(action.isEnabled())
        self.setCheckable(action.isCheckable())
        self.setChecked(action.isChecked())

    def _on_clicked(self) -> None:
        action = self._action
        group = action.actionGroup()
        if not (action.isCheckable() and action.isChecked() and group is not None and group.isExclusive()):
            action.trigger()  # a choice chosen again stays chosen
        self._follow()


class ActionCheckBox(QCheckBox):
    """A check box for an on/off command (a checkable ``action``): ticked
    while the action is on, and a click turns it on or off as its shortcut
    and menu item do (``trigger``: a dock's own toggle acts on that). The
    label is ``text`` (else the action's); the tooltip is the action's,
    with its shortcut. ``defaultAction()`` gives the action."""

    def __init__(self, action: QAction, text: str | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._action = action
        self._text = text
        self.clicked.connect(self._on_clicked)
        action.changed.connect(self._follow)
        self._follow()

    def defaultAction(self) -> QAction:  # noqa: N802 -- as QToolButton's
        return self._action

    def _follow(self) -> None:
        action = self._action
        if not isValid(action) or not isValid(self):
            return  # the window is closing: the action went first
        self.setText(self._text if self._text is not None else action.text().replace("&", ""))
        self.setToolTip(action.toolTip())
        self.setEnabled(action.isEnabled())
        self.setChecked(action.isChecked())

    def _on_clicked(self, checked: bool) -> None:
        if self._action.isChecked() != checked:
            self._action.trigger()
        self._follow()


class SegmentedControl(QFrame):
    """One choice of a few, side by side, the chosen one raised (the
    ``segmentedControl`` look of Form · JSON and the run mode). Each
    segment is a command (:meth:`add_action`): an :class:`ActionButton`
    of a checkable action, so the segment chosen follows the action
    however it is chosen (its shortcut, the menu, the palette). The
    segments are an exclusive group: one Tab stop, the arrows move in it,
    as in the other segmented controls. ``name`` is the control's
    accessible name ("Theme")."""

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("segmentedControl")
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self._row = QHBoxLayout(self)
        self._row.setContentsMargins(0, 0, 0, 0)
        self._row.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.segments: list[ActionButton] = []

    def add_action(self, action: QAction, text: str) -> ActionButton:
        """A segment labelled ``text`` for the checkable ``action``."""
        segment = ActionButton(action, text)
        segment.setObjectName("segmentButton")
        self.group.addButton(segment)
        self._row.addWidget(segment)
        self.segments.append(segment)
        return segment


class EmptyState(QWidget):
    """What an empty view or list says: a title, a line of text and, when
    there is one, the action that fills it. The one empty state of the GUI
    (UI audit UI-05, UI-15): every view, list and panel with nothing to
    show uses it.

    The full form sits in the middle of its area, its title a section
    title. ``compact``: a short form for a panel, a short list or the room
    beside a table (UI-21): left-aligned, as tall as its lines, its title a
    heading. :meth:`add_action` adds a second or third button beside the
    first, :meth:`add_detail` a widget under the text (a short list of
    reasons). ``text()`` gives the title and the text as lines, for tests
    and for copying."""

    def __init__(self, title: str, text: str = "", action: str | None = None, primary: bool = False,
                 parent: QWidget | None = None, compact: bool = False) -> None:
        super().__init__(parent)
        self.compact = compact
        align = Qt.AlignmentFlag.AlignLeft if compact else Qt.AlignmentFlag.AlignHCenter
        layout = QVBoxLayout(self)
        margin = SPACE["sm"] if compact else SPACE["lg"]
        layout.setContentsMargins(margin, margin, margin, margin)
        layout.setSpacing(SPACE["sm"])
        if not compact:
            layout.addStretch(1)
        self.title_label = set_role(QLabel(title), role="heading" if compact else "section-title")
        self.title_label.setAlignment(align)
        self.title_label.setWordWrap(True)
        layout.addWidget(self.title_label)
        self.text_label = set_role(QLabel(text), tone="secondary")
        self.text_label.setAlignment(align)
        self.text_label.setWordWrap(True)
        layout.addWidget(self.text_label)  # parent it first: shown parentless it would be a window
        self.text_label.setVisible(bool(text))
        self._details = QVBoxLayout()
        self._details.setSpacing(SPACE["xs"])
        layout.addLayout(self._details)
        self._buttons = QHBoxLayout()
        self._buttons.setSpacing(SPACE["sm"])
        if not compact:
            self._buttons.addStretch(1)
        self.button = QPushButton(action or "")
        if primary:
            set_role(self.button, variant="primary")
        self._buttons.addWidget(self.button)
        self._buttons.addStretch(1)
        layout.addLayout(self._buttons)  # parent it first: shown parentless it would be a window
        self.button.setVisible(action is not None)
        layout.addStretch(1)  # compact: the lines stay at the top when a stack gives it more room
        if compact:
            self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        self._hint_width = -1  # [px] the width the compact size hint was given for

    def sizeHint(self) -> QSize:
        """Compact: as tall as its wrapped lines at its current width, not at
        its preferred width. Its vertical policy is Maximum, so a hint for a
        wider panel cut off its last lines in a narrow one (audit 2026-12
        VC-08: the Trace panel at 277 px)."""
        hint = super().sizeHint()
        layout = self.layout()
        if self.compact and self.width() > 0 and layout is not None and layout.hasHeightForWidth():
            hint.setHeight(max(hint.height(), layout.totalHeightForWidth(self.width())))
        return hint

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self.compact and event.size().width() != self._hint_width:
            self._hint_width = event.size().width()
            self.updateGeometry()  # a new width: new line breaks, a new height

    def set_text(self, title: str, text: str = "", action: str | None = None) -> None:
        """A new title and text; ``action`` names the button, None hides it."""
        self.title_label.setText(title)
        self.text_label.setText(text)
        self.text_label.setVisible(bool(text))
        if action is not None:
            self.button.setText(action)
        self.button.setVisible(action is not None)

    def add_action(self, text: str) -> QPushButton:
        """A further button beside the first; the caller connects it."""
        button = QPushButton(text)
        self._buttons.insertWidget(self._buttons.count() - 1, button)
        return button

    def add_detail(self, widget: QWidget) -> QWidget:
        """``widget`` under the text (a short list of reasons, a note). In
        the full form it takes the middle three fifths of the width, so its
        lines wrap there and are never cut."""
        if self.compact:
            self._details.addWidget(widget)
            return widget
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(widget, 3)
        row.addStretch(1)
        self._details.addLayout(row)
        return widget

    def text(self) -> str:
        """The title and the text shown, one per line."""
        return "\n".join(label.text() for label in (self.title_label, self.text_label) if label.text())


def connect_while_alive(signal, method, sender: QObject | None = None) -> None:
    """Connect ``signal`` to ``method``, a bound method of a QObject, through
    a weak reference: ``method`` runs only while its object and its Python
    wrapper live (SRelD K-44). Use it for a signal that a child sends when
    it is deleted: an item widget's model resets (``QListWidget``,
    ``QTreeWidget``, ``QTableWidget``), and a ``QTabWidget`` or
    ``QStackedWidget`` changes its current page when a page goes.

    Why: Python's collector frees a dropped widget tree one wrapper at a
    time, and shiboken can then delete a child before its parent. The child
    sends its signal to an owner whose wrapper the collector already
    cleared, and PySide cannot find the method: "Slot 'EmptyStack::' not
    found" (the first test of a process), "Slot 'MainWindow::' not found"
    (CI). Python clears weak references before it clears the wrappers, so
    here nothing is called. Like a direct connection, the method gets the
    first arguments of the signal that it takes. ``sender``: the method
    gets it first (``QObject.sender()`` is None in a call made this way),
    also held weakly."""
    target = weakref.WeakMethod(method)
    source = None if sender is None else weakref.ref(sender)
    parameters = list(inspect.signature(method).parameters.values())[0 if sender is None else 1:]
    count = None if any(p.kind is p.VAR_POSITIONAL for p in parameters) else sum(
        p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in parameters)

    def call(*args) -> None:
        bound = target()
        if bound is None or not isValid(bound.__self__):
            return
        args = args if count is None else args[:count]
        if source is None:
            bound(*args)
            return
        emitter = source()
        if emitter is not None and isValid(emitter):
            bound(emitter, *args)

    signal.connect(call)


class CurrentPageStack(QWidget):
    """Pages of which one shows, the stack as tall as that page. A
    ``QStackedWidget`` keeps room for its tallest page, also through
    height-for-width (a form whose long rows wrap) that a hidden page's
    Ignored size policy does not stop: the ROE dialog's note sat far under
    the safe formation's four rows (visual sweep VS-16). Here the other
    pages are hidden, so the layout leaves them out. The part of
    ``QStackedWidget``'s interface that a page switch needs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._pages: list[QWidget] = []
        self._current = -1

    def addWidget(self, page: QWidget) -> int:  # noqa: N802 -- QStackedWidget's name
        self._pages.append(page)
        self._layout.addWidget(page)
        if self._current < 0:
            self._current = 0
        page.setVisible(len(self._pages) - 1 == self._current)
        return len(self._pages) - 1

    def count(self) -> int:
        return len(self._pages)

    def widget(self, index: int) -> QWidget | None:
        return self._pages[index] if 0 <= index < len(self._pages) else None

    def currentIndex(self) -> int:  # noqa: N802 -- QStackedWidget's name
        return self._current

    def currentWidget(self) -> QWidget | None:  # noqa: N802 -- QStackedWidget's name
        return self.widget(self._current)

    def setCurrentIndex(self, index: int) -> None:  # noqa: N802 -- QStackedWidget's name
        if not 0 <= index < len(self._pages):
            return
        self._current = index
        for k, page in enumerate(self._pages):
            page.setVisible(k == index)


class EmptyStack(QStackedWidget):
    """A list, tree or table view, or its :class:`EmptyState` while the
    view has no row (UI audit UI-05): never a blank box over the buttons.

    ``fit_rows``: the stack is as tall as the view's rows (a short list
    does not fill the page with blank rows) and as tall as the empty
    state while there are none; the owner puts a stretch below it. A view
    whose emptiness is not its row count (a search that hides every row)
    calls :meth:`refresh` with ``empty``.

    :meth:`hide_while_empty`: the owner's list buttons that the empty
    state's own action stands in for (Add) or that need a row (Edit,
    Remove) are hidden while it shows, so the page has one Add, not two."""

    def __init__(self, view: QAbstractItemView, empty: EmptyState, fit_rows: bool = False,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.view = view
        self.empty = empty
        self.fit_rows = fit_rows
        self._hidden_while_empty: tuple[QWidget, ...] = ()
        self._empty: bool | None = None  # what the owner said last; None: the row count
        self.addWidget(view)
        self.addWidget(empty)
        model = view.model()
        # Weakly: a QListWidget's model resets while the list is deleted, also when the collector
        # deleted the list before this stack (K-44, "Slot 'EmptyStack::' not found").
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.layoutChanged):
            connect_while_alive(signal, self._rows_changed)
        self.refresh()

    def _rows_changed(self, *_args) -> None:
        self.refresh(self._empty)

    def showing_empty(self) -> bool:
        return self.currentWidget() is self.empty

    def hide_while_empty(self, *widgets: QWidget) -> None:
        """``widgets`` hidden while the empty state shows, shown with the view.
        A widget not placed yet is shown once it has a parent: shown
        parentless it would be a window of its own, which takes the focus
        from the field the user types in."""
        self._hidden_while_empty = widgets
        for widget in widgets:
            widget.installEventFilter(self)
        self.refresh(self._empty)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt's name
        if event.type() == QEvent.Type.ParentChange and watched in self._hidden_while_empty:
            self._show_or_hide(watched, self.showing_empty())
        return super().eventFilter(watched, event)

    @staticmethod
    def _show_or_hide(widget: QWidget, empty: bool) -> None:
        if widget.parentWidget() is None:
            widget.setHidden(True)  # until placed (eventFilter): shown parentless it would be a window
        else:
            widget.setHidden(empty)

    def refresh(self, empty: bool | None = None) -> None:
        """The empty state when ``empty`` (None: when the view has no row),
        else the view; with ``fit_rows`` the height follows."""
        self._empty = empty
        if empty is None:
            empty = self.view.model().rowCount() == 0
        self.setCurrentWidget(self.empty if empty else self.view)
        for widget in self._hidden_while_empty:
            self._show_or_hide(widget, empty)
        if self.fit_rows:
            self.setMaximumHeight(self.empty.sizeHint().height() if empty else self._rows_height())

    def _rows_height(self) -> int:
        """[px] the view's rows, its header and its frame."""
        view = self.view
        rows = view.model().rowCount()
        height = 2 * view.frameWidth()
        if isinstance(view, QTableView):
            if view.horizontalHeader().isVisible():
                height += view.horizontalHeader().sizeHint().height()
            height += sum(view.rowHeight(row) for row in range(rows))
        else:
            height += sum(max(view.sizeHintForRow(row), 0) for row in range(rows))
        if view.horizontalScrollBar().isVisible():
            height += view.horizontalScrollBar().sizeHint().height()
        return max(height, view.minimumSizeHint().height())

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        self.refresh(self._empty)  # the rows' height once the style's font is known


class ScrollBody(QScrollArea):
    """A dialog's body that scrolls when the screen is too small for it
    (UI audit UI-01): it asks for the whole size of its content, so the
    dialog opens as large as before, but its minimum height is small, so
    the dialog fits the screen (``theme.dialogs``) with its buttons in
    view. Its minimum width is the content's, so it never scrolls
    sideways."""

    def __init__(self, widget: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QScrollArea.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidget(widget)
        widget.installEventFilter(self)

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 -- Qt's name
        """The content's sizes changed (a form grid lined up its labels, a
        group opened): the dialog asks this body again, so a minimum width
        measured before is not kept (audit 2026-12 VC-02)."""
        if watched is self.widget() and event.type() == QEvent.Type.LayoutRequest:
            self.updateGeometry()
        return super().eventFilter(watched, event)

    def _bar_width(self) -> int:
        return self.verticalScrollBar().sizeHint().width() + 2 * self.frameWidth()

    def sizeHint(self) -> QSize:  # noqa: N802 -- Qt's name
        widget = self.widget()
        if widget is None:
            return super().sizeHint()
        hint = widget.sizeHint()
        return QSize(hint.width() + self._bar_width(), hint.height() + 2 * self.frameWidth())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 -- Qt's name
        widget = self.widget()
        if widget is None:
            return super().minimumSizeHint()
        return QSize(widget.minimumSizeHint().width() + self._bar_width(), super().minimumSizeHint().height())


class RowHeightDelegate(QStyledItemDelegate):
    """Rows at least the theme's table-row height (:data:`theme.ROW_HEIGHT`)
    in a list or tree view."""

    def sizeHint(self, option, index) -> QSize:  # noqa: N802 -- Qt's name
        return super().sizeHint(option, index).expandedTo(QSize(0, ROW_HEIGHT))


def paint_picture_ground(painter: QPainter, rect: QRect) -> None:
    """The ground a satellite's picture stands on (LK-10): a rounded tile,
    lighter than a dark theme's surface, so that near-black solar arrays
    show; the surface itself in the light theme."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(TOKENS["bg.picture"]))
    painter.drawRoundedRect(rect, RADIUS["control"], RADIUS["control"])
    painter.restore()


def set_table_look(view: QTableView, numeric=(), rows: bool = True, docked: bool = False) -> QTableView:
    """The look of a :class:`gui.data_table.DataTable` for a table built
    another way (a ``QTableWidget``, a view over its own model; UI audit
    B9): no grid lines (surfaces, not lines), headings on the left and a
    numeric column's on the right (``numeric``, a ``QTableWidget``'s
    columns; a model aligns its own), rows at the table-row height
    (``rows``; not for a table with controls in its cells), and no frame of
    its own when it fills a dock or a panel (``docked``). Returns ``view``."""
    view.setShowGrid(False)
    header = view.horizontalHeader()
    header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    item_of = getattr(view, "horizontalHeaderItem", None)
    for column in numeric:
        item = item_of(column) if item_of is not None else None
        if item is not None:
            item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    if rows:
        view.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
    if docked:
        set_role(view, role="docked")
    return view
