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
"""The app's look drawn in C++ (``cpp/style``, decision CPP-11) against the
same style sheet drawn by Qt: each kind of control has the same size and
nearly the same picture, in each theme; and what the app's own style does
besides (combo boxes, dialogs, tooltips, message boxes)."""

import subprocess
import sys

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFrame, QGroupBox, QLabel, QLineEdit, QMenu, QMenuBar,
    QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QRadioButton, QScrollArea, QSpinBox, QStatusBar, QStyle,
    QTableWidget, QTableWidgetItem, QTabWidget, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
    QWidget,
)
from shiboken6 import Shiboken

from spacemissionstudio.gui.theme import TOKENS, apply_theme, icon, native_style, qss, set_role, state
from spacemissionstudio.gui.theme.apply import style_sheet_in_use
from spacemissionstudio.gui.theme.typography import MESSAGE_ICON_PX


@pytest.fixture(autouse=True)
def _library():
    assert native_style.library() is not None, "SMS_STYLE_LIBRARY names no library that fits"


@pytest.fixture
def look(qapp, monkeypatch):
    """``look(mode, native)``: the theme ``mode``, drawn in C++ or by Qt."""
    before = qapp.style().name(), qapp.font(), qapp.palette()
    library = native_style.library

    def put_on(mode: str, native: bool = True) -> None:
        monkeypatch.setattr(native_style, "library", library if native else lambda: None)
        apply_theme(qapp, mode)
        assert native_style.in_place(qapp) == native

    yield put_on
    qapp.setStyleSheet("")
    state.select("light")
    qapp.setStyle(before[0] or "Fusion")
    qapp.setFont(before[1])
    qapp.setPalette(before[2])


def _button(text="Compute", kind=QPushButton, on=True, name="", **properties):
    button = kind()
    button.setText(text)
    button.setObjectName(name)
    button.setEnabled(on)
    return set_role(button, **properties)


def _with_icon(button):
    button.setIcon(icon("play"))
    if isinstance(button, QToolButton):
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
    return button


def _with_menu(button):
    button.setMenu(QMenu(button))
    return button


def _checked(widget):
    widget.setCheckable(True)
    widget.setChecked(True)
    return widget


def _field(text="6928.1", on=True, read_only=False, **properties):
    field = QLineEdit(text)
    field.setEnabled(on)
    field.setReadOnly(read_only)
    field.setPlaceholderText("Search")
    return set_role(field, **properties)


def _number(kind=QDoubleSpinBox, on=True, **properties):
    box = kind()
    box.setRange(0, 10)
    box.setSuffix(" km")
    box.setEnabled(on)
    return set_role(box, **properties)


def _choice(on=True, **properties):
    choice = QComboBox()
    choice.addItems(["Cartesian state", "Two-line elements"])
    choice.setEnabled(on)
    return set_role(choice, **properties)


def _frame(name="", **properties):
    frame = set_role(QFrame(), **properties)
    frame.setObjectName(name)
    QVBoxLayout(frame).addWidget(QLabel("Inside"))
    return frame


def _group(title="Drag"):
    group = QGroupBox(title)
    layout = QVBoxLayout(group)
    layout.addWidget(QLabel("The least width of this box is that of this line"))
    return group


def _tabs():
    tabs = QTabWidget()
    tabs.addTab(QLabel("Page"), "First")
    tabs.addTab(QLabel("Page"), "Second tab")
    return tabs


def _progress():
    bar = QProgressBar()
    bar.setValue(40)
    bar.setTextVisible(False)
    return bar


def _scrolled():
    area = QScrollArea()
    long = QLabel("one line\n" * 40)
    area.setWidget(long)
    return area


def _tree():
    tree = QTreeWidget()
    tree.setHeaderLabels(["Name", "Value"])
    parent = QTreeWidgetItem(tree, ["Parent", "1"])
    QTreeWidgetItem(QTreeWidgetItem(parent, ["Child", "2"]), ["Hidden", "3"])
    parent.setExpanded(True)
    parent.setCheckState(0, Qt.CheckState.Checked)
    return tree


def _table():
    table = QTableWidget(2, 2)
    table.setHorizontalHeaderLabels(["A", "Long header"])
    for row in range(2):
        for column in range(2):
            table.setItem(row, column, QTableWidgetItem(f"{row}{column}"))
    table.selectRow(1)
    return table


def _bar(kind):
    bar = kind()
    if kind is QMenuBar:
        for name in ("&File", "&Edit"):
            bar.addMenu(name)
    elif kind is QStatusBar:
        bar.setSizeGripEnabled(False)
        bar.addPermanentWidget(_button("Reference data", QToolButton))  # as in the app: it gives the bar its height
        bar.showMessage("Ready.")
    else:
        bar.addAction("Run")
        bar.addSeparator()
        bar.addAction("Stop")
    return bar


CONTROLS = {
    "button": _button,
    "button off": lambda: _button(on=False),
    "button primary": lambda: _button(variant="primary"),
    "button primary off": lambda: _button(on=False, variant="primary"),
    "button ghost": lambda: _button(variant="ghost"),
    "button danger": lambda: _button(variant="danger"),
    "button chip": lambda: _checked(_button(role="chip")),
    "button with an icon": lambda: _with_icon(_button()),
    "button with a menu": lambda: _with_menu(_button("Export...")),
    "button with both": lambda: _with_menu(_with_icon(_button("Export...", variant="ghost"))),
    "tool button with an icon": lambda: _with_icon(_button(kind=QToolButton, variant="secondary")),
    "tool button": lambda: _button(kind=QToolButton),
    "tool button checked": lambda: _checked(_button(kind=QToolButton)),
    "tool button secondary": lambda: _button(kind=QToolButton, variant="secondary"),
    "tool button primary": lambda: _button(kind=QToolButton, name="primaryToolButton"),
    "tool button of the rail": lambda: _checked(_button(kind=QToolButton, name="railButton")),
    "field": _field,
    "field off": lambda: _field(on=False),
    "field empty": lambda: _field(""),
    "field to read": lambda: _field(read_only=True),
    "field wrong": lambda: _field(state="error"),
    "number": _number,
    "number off": lambda: _number(on=False),
    "number whole": lambda: _number(QSpinBox),
    "number doubtful": lambda: _number(state="warning"),
    "choice": _choice,
    "choice off": lambda: _choice(on=False),
    "text": lambda: QPlainTextEdit("one\ntwo"),
    "text code": lambda: set_role(QPlainTextEdit("one\ntwo"), role="mono"),
    "check": lambda: QCheckBox("Drag"),
    "check on": lambda: _checked(QCheckBox("Drag")),
    "check series": lambda: set_role(_checked(QCheckBox("Drag")), series="2"),
    "radio on": lambda: _checked(QRadioButton("Drag")),
    "group": _group,
    "group with a longer title": lambda: _group("Solar pressure"),
    "group to tick": lambda: _checked(_group("Solar pressure")),
    "tabs": _tabs,
    "progress": _progress,
    "scroll bar": _scrolled,
    "tree": _tree,
    "table": _table,
    "menu bar": lambda: _bar(QMenuBar),
    "tool bar": lambda: _bar(QToolBar),
    "status bar": lambda: _bar(QStatusBar),
    "card": lambda: _frame(role="card"),
    "card selected": lambda: _frame("templateCard", role="card", selected="true"),
    "banner": lambda: _frame("problemBanner"),
    "nav rail": lambda: _frame("navRail"),
    **{f"label {role}": (lambda role=role: set_role(QLabel("Semi-major axis"), role=role))
       for role in ("caption", "heading", "section-title", "page-title", "display", "mono", "hint", "toast")},
    **{f"label {tone}": (lambda tone=tone: set_role(QLabel("Semi-major axis"), tone=tone))
       for tone in ("secondary", "link", "critical", "normal")},
    "badge": lambda: set_role(QLabel("Valid"), badge="normal"),
}


def _shown(qtbot, make) -> tuple[tuple[int, int], np.ndarray]:
    """The size ``make()`` asks for, and its picture (height, width, 3) in a window."""
    window = QWidget()
    qtbot.addWidget(window)
    layout = QVBoxLayout(window)
    widget = make()
    layout.addWidget(widget)
    layout.addStretch(1)
    window.resize(360, 260)
    window.show()
    qtbot.waitExposed(window)
    if isinstance(widget, QTreeWidget | QTableWidget):
        widget.scheduleDelayedItemsLayout()  # Qt keeps the row heights from before the sheet otherwise
    if widget.focusWidget() is not None:
        widget.focusWidget().clearFocus()
    widget.clearFocus()
    qtbot.wait(1)
    picture = window.grab().toImage().convertToFormat(QImage.Format.Format_RGB888)
    rows = np.frombuffer(picture.constBits(), np.uint8).reshape(picture.height(), picture.bytesPerLine())
    pixels = rows[:, :3 * picture.width()].reshape(picture.height(), picture.width(), 3).astype(int)
    size = widget.sizeHint().toTuple()
    window.close()
    return size, pixels


def _drawn(pixels: np.ndarray) -> tuple[int, ...]:
    """Where a picture is not its corner's colour: left, top, right and bottom, and how many pixels."""
    rows, columns = np.nonzero(np.abs(pixels - pixels[-1, -1]).max(axis=2) > 40)
    return (*map(int, (columns.min(), rows.min(), columns.max(), rows.max())), len(rows)) if len(rows) else ()


@pytest.mark.parametrize("mode", ("light", "dark", "dim"))
def test_the_whole_style_sheet_is_read(qapp, look, mode, caplog):
    """The C++ style knows every selector and property of the app's sheet."""
    look(mode)
    assert caplog.records == []
    assert style_sheet_in_use(qapp) == qss.stylesheet(TOKENS, state.SERIES_COLORS)
    assert qapp.styleSheet() == ""  # Qt draws none


@pytest.mark.parametrize("mode", ("light", "dark"))
def test_every_control_looks_as_qt_draws_it(qtbot, look, mode):
    """Each control asks for the same size, and its picture differs only in
    the edges of round corners."""
    look(mode, native=False)
    wanted = {name: _shown(qtbot, make) for name, make in CONTROLS.items()}
    look(mode)
    wrong = {}
    for name, make in CONTROLS.items():
        size, pixels = _shown(qtbot, make)
        different = int((np.abs(pixels - wanted[name][1]).max(axis=2) > 40).sum())
        if size != wanted[name][0] or different > 40:
            wrong[name] = (size, wanted[name][0], different, _drawn(pixels), _drawn(wanted[name][1]))
    assert wrong == {}


def test_a_live_switch_reaches_what_is_shown(qtbot, look):
    """A theme change gives a label shown the new theme's colour, and no
    sheet at all leaves nothing of the look behind."""
    look("light")
    label = set_role(QLabel("Semi-major axis"), tone="link")
    qtbot.addWidget(label)
    label.show()
    colours = []
    for mode in ("light", "dark"):
        look(mode)
        colours.append(label.palette().color(label.foregroundRole()).name().upper())
        assert colours[-1] == TOKENS["text.link"].upper()
    assert colours[0] != colours[1]
    native_style.show("")
    assert label.palette().color(label.foregroundRole()).name().upper() == TOKENS["text.primary"].upper()


def test_combo_boxes_dialogs_and_tooltips_are_prepared(qtbot, look):
    """What the app's style does as Qt polishes them (``theme.style``)."""
    look("light")
    choice, dialog = QComboBox(), QDialog()
    qtbot.addWidget(choice)
    qtbot.addWidget(dialog)
    choice.show()
    dialog.show()
    assert choice.view().property("smsPrepared")
    assert dialog.property("smsOwnMinimumHeight") is not None
    assert choice.style().styleHint(QStyle.StyleHint.SH_ComboBox_Popup, None, choice) == 0


def test_a_question_shows_the_caution_sign(look):
    """A message box has the theme's icon at the theme's size, also before
    it is shown."""
    look("light")
    box = QMessageBox(QMessageBox.Icon.Question, "Unsaved changes", "Save them?")
    caution = icon("triangle-alert", "status.caution").pixmap(MESSAGE_ICON_PX).toImage()
    assert box.iconPixmap().toImage() == caution.convertToFormat(box.iconPixmap().toImage().format())


def test_a_menu_has_room_for_its_entries(qtbot, look):
    """An entry is as wide as its icon, its words and its shortcut need."""
    look("light")
    menu = QMenu()
    qtbot.addWidget(menu)
    long = menu.addAction(icon("plus", "text.secondary"), "Compute the Sun-synchronous inclination for this altitude")
    long.setShortcut("Ctrl+Shift+I")
    menu.addAction("Undo")
    metrics = menu.fontMetrics()
    needed = metrics.horizontalAdvance(long.text()) + metrics.horizontalAdvance("Ctrl+Shift+I") + 16
    menu.ensurePolished()
    assert menu.actionGeometry(long).width() >= needed + 36  # [px] and the entry's padding


def test_a_button_shows_the_colour_the_user_picked(qtbot, look):
    """The model editor's colour of a part: a button with its own style
    sheet over the app's, the same size and the same colour."""
    from spacemissionstudio.gui.theme.palettes import swatch_style

    sizes = []
    for native in (False, True):
        look("light", native)
        button = _button("#1E3C5A")
        qtbot.addWidget(button)
        sizes.append(button.sizeHint().toTuple())
        button.setStyleSheet(swatch_style("#1E3C5A", TOKENS["border.strong"], TOKENS["border.focus"]))
        button.show()
        sizes.append(button.sizeHint().toTuple())
        assert button.grab().toImage().pixelColor(6, button.height() // 2).name() == "#1e3c5a", native
    assert len(set(sizes)) == 1, sizes


def test_the_program_ends_without_a_crash():
    """The style outlives nothing and frees nothing twice when the program
    ends with windows open."""
    script = """
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QVBoxLayout, QWidget
app = QApplication([])
from spacemissionstudio.gui.theme import apply_theme, native_style
apply_theme(app, "light")
assert native_style.in_place(app)
window = QWidget()
layout = QVBoxLayout(window)
for widget in (QLabel("a"), QComboBox()):
    layout.addWidget(widget)
window.show()
app.processEvents()
apply_theme(app, "dark")
print("done")
"""
    ended = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60, check=False)
    assert (ended.returncode, ended.stdout.strip()) == (0, "done"), ended.stderr[-2000:]


def test_a_style_that_qt_deleted_leaves_no_object_in_python(qapp, look):
    """PySide6's object for the C++ style ends with it: a leftover one was taken for whatever Qt put in its place,
    and the process ended with "free(): invalid pointer"."""
    look("light")
    style = native_style._style[0][1]
    assert Shiboken.isValid(style)
    qapp.setStyle("Fusion")  # Qt deletes the style in use
    assert not Shiboken.isValid(style)
