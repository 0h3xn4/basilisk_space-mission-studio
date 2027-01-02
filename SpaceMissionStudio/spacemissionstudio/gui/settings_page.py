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

"""The Settings area (UI overhaul plan §5.2): every preference of the app,
each section under the other on one page. The list of the sections at the
left goes to one and follows the scrolling; **Find a setting** above it
keeps the sections that hold the words typed (decision PREF-1). A page too
narrow for both leaves the list out.

This module has the page, Appearance, Reference data, Network, Change
history, Firmware, Layout and About. Start and files, Runs, Plots, and Back
up and reset are in :mod:`gui.settings_preferences`, Keyboard in
:mod:`gui.settings_shortcuts`.

Every command is one of the window's action registry (:mod:`gui.actions`)
and looks like the control it is (UI audit UI-11): the theme a segmented
control, an on/off command a check box, any other a framed button
(:mod:`gui.widgets` ``SegmentedControl``, ``ActionCheckBox``,
``ActionButton``). Each follows its command, however it is run (a
shortcut, a menu, the palette). The settings are forms on one label
column (``widgets.finish_form``, UI audit B6). The shortcut list is a
``DataTable`` generated from the registry (UI-33), so this page and the
command palette agree. The UI scale and reduce motion (M8) are
preferences, not commands: they are set here only.

Settings › Firmware keeps the C compiler of firmware in the loop
(decision FIL-1, slice FIL-02): a path, or empty for automatic. **Find
Compilers** searches and probes them in a worker (``fil.compilers``;
design rule 6) and lists each with its probe result.
"""

from __future__ import annotations

import weakref

from dataclasses import dataclass

from PySide6.QtCore import QEvent, QPoint, Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .. import history, network
from .background_threads import start_detached
from .data_table import DataTable, Row
from .settings_preferences import PreferenceSections
from .settings_shortcuts import ShortcutSection
from .theme import (CONTENT_MAX_WIDTH_PX, PAGE_TREE_WIDTH, ROW_HEIGHT, SPACE, UI_SCALES, largest_fitting_ui_scale, reduce_motion,
                    set_reduce_motion, set_role, set_ui_scale_setting, ui_scale_setting)
from .value_sheet import ValueTable
from .widgets import ActionButton, ActionCheckBox, ComboBox, SegmentedControl, connect_while_alive, finish_form


# The tip after the first run (slice TR-R1a-27): shown once per user, kept in the settings file.
TRACE_TIP = "Click any number or plot point to see how it was computed (Ctrl+Shift+I)"
_TRACE_TIP_KEY = "tips/trace_tip_shown"


def _tips_settings():
    from pathlib import Path

    from PySide6.QtCore import QSettings

    return QSettings(str(Path.home() / ".spacemissionstudio" / "settings.ini"), QSettings.Format.IniFormat)


def trace_tip_shown() -> bool:
    """Whether this user has seen the tip on traces."""
    return str(_tips_settings().value(_TRACE_TIP_KEY, "false")).lower() == "true"


def set_trace_tip_shown(shown: bool) -> None:
    settings = _tips_settings()
    settings.setValue(_TRACE_TIP_KEY, "true" if shown else "false")
    settings.sync()


# (key, title, what it is for)
_SECTIONS: tuple[tuple[str, str, str], ...] = (
    ("appearance", "Appearance", "The theme applies at once, to every open view; the UI scale when the app "
                                 "starts again (Restart now)."),
    ("files", "Start and files", "What the app shows first, and where it looks for your files."),
    ("runs", "Runs", "What happens around a run. None of these changes a number of its results."),
    ("plots", "Plots", "How Results › Plots shows and exports plots. The numbers and the CSV files stay the same."),
    ("layout", "Layout", "The navigation rail, the inspector and the Problems panel; Reset layout puts them "
                         "back as a new window has them."),
    ("keyboard", "Keyboard", "Every command with a shortcut. Ctrl+K finds any command by name. Give a command that "
                             "you use often a shortcut of your own: the app's shortcuts keep working."),
    ("reference_data", "Reference data", "The SPICE kernels, gravity fields, magnetic model, space weather and "
                                         "Earth orientation files, with their sources, dates and checksums."),
    ("network", "Network", "SpaceMissionStudio reaches the network only for a download you start, and "
                         "only the addresses listed for it. Offline, no download can start."),
    ("history", "Change history", "Each save records what it changed beside the scenario "
                                  "(mission.history.jsonl), with this name as its author; the command line uses "
                                  "it too. Empty: your user name."),
    ("firmware", "Firmware", "The C compiler that builds your firmware for firmware in the loop (FIL). "
                             "Automatic: the first compiler that passes the probe, in the order of the manual."),
    ("backup", "Back up and reset", "Your preferences are in the app's settings on this computer, not in your "
                                    "scenarios. Take them to another computer in a file, or go back to the "
                                    "defaults. A file leaves out what belongs to one computer: the folder of your "
                                    "files, the plot drawing, the compiler, the offline choice and your name."),
    ("about", "About", ""),
)
_NAV_FROM_WIDTH_PX = 760  # [px] a page narrower than this has no room for the list of the sections

# The theme's segments: (command, label)
_THEMES = (("view.theme.system", "System"), ("view.theme.light", "Light"), ("view.theme.dark", "Dark"),
           ("view.theme.dim", "Dim"))

# Settings › Layout: (row label, ((command, check box label), ...))
_LAYOUT_ROWS = (
    ("Panels", (("view.menu_bar", "Menu bar"), ("view.inspector", "Inspector"), ("view.problems", "Problems"))),
    ("Status bar", (("view.status_details", "All details"),)),
    ("Navigation rail", (("view.rail_icons", "Icons only"),)),
)

_COMPILER_HEADERS = ("Compiler", "Found by", "Target", "Probe", "Path")
_PROBE_COLUMN = 3
# A probe's result: the word shown, its icon and the icon's and the word's inks (never colour alone).
_PROBE_MARKS = {
    "passed": ("circle-check", "status.normal", "status.normal.text"),
    "failed": ("circle-x", "status.critical", "status.critical.text"),
    "none": ("circle-minus", "text.secondary", "text.secondary"),
}


class _CompilerSearch(QThread):
    """``fil.compilers.find_compilers`` in a worker: it starts programs
    and waits for them (design rule 6). It has no parent and runs to its
    end on its own (``background_threads.start_detached``): as the page's
    Qt child, a window closed during a probe waited 30 s, then Qt ended the
    process (review of #424, 2026-12-12; SRelD K-44). Cancel stops the
    compiler that runs."""

    found = Signal(object)  # fil.compilers.Finding
    failed = Signal(str)
    step = Signal(str)

    def __init__(self, chosen: str) -> None:
        super().__init__()
        self._chosen = chosen
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        from ..fil import compilers

        try:
            self.found.emit(compilers.find_compilers(self._chosen, progress=self.step.emit,
                                                     cancelled=lambda: self._cancel))
        except compilers.Cancelled:
            self.failed.emit("Search cancelled.")
        except Exception as exc:  # noqa: BLE001 -- shown on the page, not raised in the thread
            self.failed.emit(f"The search failed: {type(exc).__name__}: {exc}")


class _Note(QLabel):
    """A wrapped note in a form's field column, in the secondary tone,
    hidden with its (empty) label while it has no text. Qt's guess at a
    wrapped label's height lays it out narrow (three lines for one, the
    text then floats in the middle of the row): the note answers for the
    width it has, as ``value_sheet.NoteList`` does."""

    def __init__(self, buddy: QLabel) -> None:
        super().__init__("")
        self._buddy = buddy
        set_role(self, tone="secondary")
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setText("")

    def setText(self, text: str) -> None:  # noqa: N802 -- Qt's name
        super().setText(text)
        self.setVisible(bool(text))
        self._buddy.setVisible(bool(text))
        self.updateGeometry()

    def sizeHint(self):  # noqa: N802 -- Qt's name
        hint = super().sizeHint()
        if self.testAttribute(Qt.WidgetAttribute.WA_Resized) and self.width() > 0:
            hint.setHeight(self.heightForWidth(self.width()))
        return hint

    def minimumSizeHint(self):  # noqa: N802 -- Qt's name
        hint = super().minimumSizeHint()
        hint.setHeight(min(hint.height(), self.sizeHint().height()))
        return hint

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        if event.oldSize().width() != event.size().width():
            self.updateGeometry()


def ui_scale_fit_text(widget: QWidget) -> str:
    """The largest UI scale at which the main window fits the screen that
    ``widget`` is on, as a sentence; "" without a screen."""
    import os

    from PySide6.QtGui import QGuiApplication

    screen = widget.screen() or QGuiApplication.primaryScreen()
    if screen is None:
        return ""
    try:
        factor = float(os.environ.get("QT_SCALE_FACTOR", "1"))  # the scale this app runs at
    except ValueError:
        factor = 1.0
    area = screen.availableGeometry()
    largest = largest_fitting_ui_scale((round(area.width() * factor), round(area.height() * factor)))
    return f"On this screen the window fits up to {largest} %."


@dataclass(frozen=True)
class Setting:
    """One row of a section, for the command palette."""

    section: str  # the section's key
    label: str  # "Saved runs"
    words: str  # what its controls say
    widget: QWidget


def _words_of(widget: QWidget, tooltips: bool = True) -> str:
    """What ``widget`` and the controls in it say: labels, entries and, with ``tooltips``, those."""
    words = []
    for part in (widget, *widget.findChildren(QWidget)):
        if isinstance(part, (QLabel, QAbstractButton)):
            words.append(part.text().replace("&", ""))
        if isinstance(part, QComboBox):
            words += [part.itemText(index) for index in range(part.count())]
        if tooltips:
            words.append(part.toolTip())
    return " ".join(word for word in words if word)


class SettingsPage(PreferenceSections, ShortcutSection, QScrollArea):
    """The settings, one section under the other, and the list of them."""

    learn_shown_changed = Signal(bool)  # Start and files › Home › Learn: MainWindow shows or hides it on Home
    preference_changed = Signal(str)  # a key of gui.preferences, "" for all of them: MainWindow applies it

    def __init__(self, commands, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        # Weakly: the registry holds the window, and a child holding the
        # window would keep it alive once closed (test_a_closed_window_is_freed).
        self._commands = weakref.ref(commands)
        self.setWidgetResizable(True)
        body = QWidget()
        body.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        self.setWidget(body)
        self._layout = QVBoxLayout(body)
        self._layout.setContentsMargins(SPACE["xl"], SPACE["lg"], SPACE["xl"], SPACE["lg"])
        self._layout.setSpacing(SPACE["sm"])
        self.section_titles: dict[str, QLabel] = {}
        self.section_parts: dict[str, QWidget] = {}  # a section's heading and rows: hidden while not found
        # Each command's control: an ActionButton, a theme segment or an ActionCheckBox.
        self.buttons: dict[str, QWidget] = {}
        self.preference_controls: dict[str, QWidget] = {}  # a key of gui.preferences -> its list or check box
        page_layout = self._layout
        for key, title, text in _SECTIONS:
            part = QWidget()
            self._layout = QVBoxLayout(part)  # where the section's rows go
            self._layout.setContentsMargins(0, 0, 0, SPACE["lg"])
            self._layout.setSpacing(SPACE["sm"])
            heading = set_role(QLabel(title), role="section-title")
            heading.setObjectName(f"settings_{key}")
            self.section_titles[key] = heading
            self.section_parts[key] = part
            self._layout.addWidget(heading)
            if text:
                line = set_role(QLabel(text), tone="secondary")
                line.setWordWrap(True)
                self._layout.addWidget(line)
            getattr(self, f"_build_{key}")()
            page_layout.addWidget(part)
        self._layout = page_layout
        self.nothing_found = set_role(QLabel(""), tone="secondary")
        self.nothing_found.setWordWrap(True)
        self.nothing_found.hide()
        self._layout.addWidget(self.nothing_found)
        self._layout.addStretch(1)
        finish_form(body)  # one label column, fields at their widths (UI audit B6)
        self._build_list()

    def sections(self) -> list[tuple[str, str]]:
        """(key, title) of each section, in order."""
        return [(key, title) for key, title, _text in _SECTIONS]

    def settings(self) -> list[Setting]:
        """Each labelled row of the page, for the command palette."""
        found = []
        for key, part in self.section_parts.items():
            for form in part.findChildren(QFormLayout):
                for row in range(form.rowCount()):
                    label = form.itemAt(row, QFormLayout.ItemRole.LabelRole)
                    field = form.itemAt(row, QFormLayout.ItemRole.FieldRole)
                    if label is None or field is None or not label.widget().text():
                        continue
                    found.append(Setting(key, label.widget().text(), _words_of(field.widget(), tooltips=False),
                                         field.widget()))
        return found

    def show_section(self, key: str) -> None:
        """Scroll ``key``'s section to the top and refresh what it lists."""
        if key == "keyboard":
            self.refresh_shortcuts()
        elif key == "runs":
            self.refresh_saved_runs()
        if self.section_parts[key].isHidden():
            self.find_edit.clear()
        self._aim(key)

    def _aim(self, key: str, widget: QWidget | None = None) -> None:
        """Scroll to ``key``'s section, and to ``widget`` in it: now, and
        again once a page that was not on show, or hid sections, is laid
        out, unless the user scrolled in between."""
        self._goal = (key, widget)
        self._scroll_to_goal()
        self._aim_timer.start()

    def _scroll_to_goal(self) -> None:
        if self._goal is None:
            return
        key, widget = self._goal
        self._scrolling = True  # a last, short section cannot reach the top: the list still shows it
        self.verticalScrollBar().setValue(self._top_of(key) - SPACE["sm"])
        if widget is not None:
            self.ensureWidgetVisible(widget)
        self._scrolling = False
        self._mark_section(key)

    def show_setting(self, setting: Setting) -> None:
        """Go to ``setting`` and put the keyboard focus on its control."""
        self.show_section(setting.section)
        self._aim(setting.section, setting.widget)
        controls = [setting.widget, *setting.widget.findChildren(QWidget)]
        control = next((c for c in controls if c.isEnabled() and c.focusPolicy() & Qt.FocusPolicy.TabFocus), None)
        if control is not None:
            self._scrolling = True  # Qt scrolls to the focus
            control.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self._scrolling = False

    # -- the list of the sections ------------------------------------------------------------------
    def _build_list(self) -> None:
        """Find a setting and the sections, in the margin left of the page."""
        self.section_list_box = QWidget(self)
        layout = QVBoxLayout(self.section_list_box)
        layout.setContentsMargins(SPACE["lg"], SPACE["lg"], 0, SPACE["lg"])
        layout.setSpacing(SPACE["sm"])
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("Find a setting")
        self.find_edit.setAccessibleName("Find a setting")
        self.find_edit.setToolTip("Show the sections whose settings have these words")
        self.find_edit.textChanged.connect(self._on_find)
        layout.addWidget(self.find_edit)
        self.section_list = QListWidget()
        self.section_list.setAccessibleName("Sections of the settings")
        self.section_list.addItems([title for _key, title, _text in _SECTIONS])
        self.section_list.setCurrentRow(0)
        self.section_list.currentRowChanged.connect(self._on_section_chosen)
        self.section_list.itemClicked.connect(lambda item: self._on_section_chosen(self.section_list.row(item)))
        layout.addWidget(self.section_list)
        self._scrolling = False  # show_section scrolls, not the user
        self._goal: tuple[str, QWidget | None] | None = None  # where _aim goes
        self._aim_timer = QTimer(self)
        self._aim_timer.setSingleShot(True)
        self._aim_timer.setInterval(50)  # [ms] after the layouts and the form grid settled
        self._aim_timer.timeout.connect(self._scroll_to_goal)
        self.verticalScrollBar().valueChanged.connect(self._on_scrolled)
        self._place_list()

    def _place_list(self) -> None:
        """The list beside the page, or none when the page is narrow."""
        room = self.width() >= _NAV_FROM_WIDTH_PX
        width = PAGE_TREE_WIDTH["min"] + SPACE["lg"] if room else 0
        if self.viewportMargins().left() != width:
            self.setViewportMargins(width, 0, 0, 0)
        frame = self.contentsRect()
        self.section_list_box.setGeometry(frame.left(), frame.top(), width, frame.height())
        self.section_list_box.setVisible(room)
        if not room and self.find_edit.text():
            self.find_edit.clear()  # no section stays hidden by words that nobody sees

    def resizeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().resizeEvent(event)
        if hasattr(self, "section_list_box"):
            self._place_list()

    def changeEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().changeEvent(event)
        if event.type() in (QEvent.Type.StyleChange, QEvent.Type.FontChange) and hasattr(self, "section_list"):
            self.section_list.doItemsLayout()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt's name
        super().showEvent(event)
        self.section_list.doItemsLayout()  # the rows got their height before the style sheet reached them
        self.refresh_saved_runs()

    def _top_of(self, key: str) -> int:
        """[px] where ``key``'s heading is on the page."""
        return self.section_titles[key].mapTo(self.widget(), QPoint(0, 0)).y()

    def _mark_section(self, key: str) -> None:
        self.section_list.blockSignals(True)
        self.section_list.setCurrentRow(list(self.section_parts).index(key))
        self.section_list.blockSignals(False)

    def _on_section_chosen(self, row: int) -> None:
        if row >= 0:
            self.show_section(list(self.section_parts)[row])

    def _on_scrolled(self, value: int) -> None:
        """The list follows: the last section whose heading is at the top or above."""
        if self._scrolling:
            return
        self._goal = None
        shown = [key for key, part in self.section_parts.items() if not part.isHidden()]
        passed = [key for key in shown if self._top_of(key) <= value + SPACE["xl"]]
        if shown:
            self._mark_section(passed[-1] if passed else shown[0])

    def _on_find(self, text: str) -> None:
        """Keep the sections that have every word of ``text``."""
        words = text.lower().split()
        shown = []
        for key, title, about in _SECTIONS:
            part = self.section_parts[key]
            says = f"{title} {about} {_words_of(part)}".lower() if words else ""
            if words and key == "keyboard":
                says += " ".join(self._command_names()).lower()
            part.setVisible(all(word in says for word in words))
            self.section_list.setRowHidden(list(self.section_parts).index(key), part.isHidden())
            if not part.isHidden():
                shown.append(key)
        self.nothing_found.setVisible(not shown)
        self.nothing_found.setText(f"No setting has “{text.strip()}”. Ctrl+K finds commands and pages.")
        if shown:
            self._aim(shown[0])

    # -- building blocks -----------------------------------------------------------------------
    def _form(self) -> QFormLayout:
        """A section's form; every form of the page shares one label column."""
        form = QFormLayout()
        form.setContentsMargins(0, 0, 0, 0)
        form.setHorizontalSpacing(SPACE["md"])
        form.setVerticalSpacing(SPACE["sm"])
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        self._layout.addLayout(form)
        return form

    @staticmethod
    def _note(form: QFormLayout) -> _Note:
        """A note under the row above, in ``form``'s field column; hidden while empty."""
        buddy = QLabel("")
        note = _Note(buddy)
        form.addRow(buddy, note)
        return note

    @staticmethod
    def _holder(*widgets: QWidget, row: bool = True) -> QWidget:
        """``widgets`` as one field: side by side (``row``; a path takes the
        room there is, else a stretch is after them) or one under the other."""
        holder = QWidget()
        layout = QHBoxLayout(holder) if row else QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"] if row else SPACE["xs"])
        for widget in widgets:
            layout.addWidget(widget, int(isinstance(widget, QLineEdit)))
        if row and not any(isinstance(widget, QLineEdit) for widget in widgets):
            layout.addStretch(1)
        return holder

    def _row(self, command_ids: tuple[str, ...]) -> None:
        """A row of framed buttons, one per command, at the left."""
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        for command_id in command_ids:
            row.addWidget(self._button(command_id))
        row.addStretch(1)
        self._layout.addLayout(row)

    def _button(self, command_id: str) -> ActionButton:
        button = ActionButton(self._commands().action(command_id))
        self.buttons[command_id] = button
        return button

    def _check_box(self, command_id: str, text: str) -> ActionCheckBox:
        box = ActionCheckBox(self._commands().action(command_id), text)
        self.buttons[command_id] = box
        return box

    # -- the sections ---------------------------------------------------------------------------
    def _build_appearance(self) -> None:
        form = self._form()
        self.theme_control = SegmentedControl("Theme")
        for command_id, label in _THEMES:
            self.buttons[command_id] = self.theme_control.add_action(self._commands().action(command_id), label)
        form.addRow("Theme", self._holder(self.theme_control))
        self.ui_scale = ComboBox()  # the wheel does not change it
        for percent in UI_SCALES:
            self.ui_scale.addItem(f"{percent} %", percent)
        self.ui_scale.setCurrentIndex(UI_SCALES.index(ui_scale_setting()))
        self.ui_scale.setToolTip("The size of text and controls, up to 200 %. It applies when SpaceMissionStudio "
                                 "starts: Restart now applies it at once.")
        self.ui_scale.setAccessibleName("UI scale")
        self.ui_scale.currentIndexChanged.connect(self._on_ui_scale)
        self.ui_scale_note = set_role(QLabel(""), tone="secondary")
        # Qt reads the scale only when the app starts; a restart applies it at once (audit 2026-12 HF-18).
        self.restart_button = QPushButton("Restart now")
        self.restart_button.setToolTip("Close SpaceMissionStudio (it asks about unsaved changes first) and start it "
                                       "again with the new UI scale")
        self.restart_button.setAccessibleName("Restart now with the new UI scale")
        self.restart_button.setVisible(False)
        self.restart_button.clicked.connect(self.restart_now)
        form.addRow("UI scale", self._holder(self.ui_scale, self.restart_button, self.ui_scale_note))
        # The largest scale at which the window fits this screen (audit 2026-12 VC-01): a larger one leaves
        # the window larger than the screen, its status bar and right edge off it.
        self.ui_scale_fit = set_role(QLabel(ui_scale_fit_text(self)), tone="secondary")
        form.addRow("", self.ui_scale_fit)
        self.reduce_motion = QCheckBox("Reduce motion")
        self.reduce_motion.setToolTip("Notifications appear and go at once, without fading, and busy bars stand "
                                      "still. Until you set it, it follows the system's animation setting.")
        self.reduce_motion.setChecked(reduce_motion())
        self.reduce_motion.toggled.connect(set_reduce_motion)
        form.addRow("Motion", self.reduce_motion)

    def _trace_tip_box(self) -> QCheckBox:
        """Settings › Runs › Tips: the tip on traces once more."""
        box = QCheckBox("After the next run, the tip on how a number was computed")
        box.setToolTip(f"Once per user: \"{TRACE_TIP}\"")
        box.setChecked(not trace_tip_shown())
        box.toggled.connect(lambda on: set_trace_tip_shown(not on))
        return box

    def refresh_appearance(self) -> None:
        """UI scale and Motion as kept; the theme follows its command."""
        index = UI_SCALES.index(ui_scale_setting())
        if index != self.ui_scale.currentIndex():
            self.ui_scale.setCurrentIndex(index)  # with its note and Restart now
        self.reduce_motion.blockSignals(True)
        self.reduce_motion.setChecked(reduce_motion())
        self.reduce_motion.blockSignals(False)

    def _on_ui_scale(self, index: int) -> None:
        set_ui_scale_setting(self.ui_scale.itemData(index))
        self.ui_scale_note.setText("Applies at the next start.")
        self.restart_button.setVisible(True)

    def restart_now(self) -> None:
        """Close the window, as File > Exit does (unsaved changes, a run
        still going), and start the app again with the new UI scale."""
        from . import restart

        if self.window().close():
            restart.start_again()

    def _build_history(self) -> None:
        form = self._form()
        self.author_edit = QLineEdit(history.set_author_name())
        self.author_edit.setPlaceholderText(history.default_author())
        self.author_edit.setToolTip("Your name, as the change history records it; empty: your user name")
        self.author_edit.setAccessibleName("Author")
        self.author_edit.editingFinished.connect(self._on_author)
        form.addRow("Author", self.author_edit)
        self.author_note = self._note(form)

    def _build_network(self) -> None:
        form = self._form()
        self.offline_box = QCheckBox("Work offline: no downloads")
        self.offline_box.toggled.connect(self._on_offline)
        form.addRow("Network use", self.offline_box)
        self.network_note = self._note(form)
        # Each host on its own row, under the purpose it is contacted for.
        rows = [[purpose.label if index == 0 else "", host] for purpose in network.PURPOSES.values()
                for index, host in enumerate(purpose.hosts)]
        self.network_hosts = ValueTable("Hosts it may contact, by purpose", ["Purpose", "Host"], rows)
        self._layout.addWidget(self.network_hosts)
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        self.network_log_button = QPushButton("Open the network log")
        self.network_log_button.setToolTip(f"Every network use allowed or refused: {network.log_path()}")
        self.network_log_button.clicked.connect(self._open_network_log)
        row.addWidget(self.network_log_button)
        row.addStretch(1)
        self._layout.addLayout(row)
        self.refresh_network()

    def refresh_network(self) -> None:
        """Show the policy in effect; the box is locked when an administrator
        or the environment sets it."""
        current = network.policy()
        self.offline_box.blockSignals(True)
        self.offline_box.setChecked(current.offline)
        self.offline_box.blockSignals(False)
        self.offline_box.setEnabled(not current.locked)
        note = current.describe()
        if current.locked:
            note += " You cannot change this here."
        self.network_note.setText(note)

    def _on_offline(self, offline: bool) -> None:
        try:
            network.set_user_offline(offline)
        except (OSError, PermissionError) as exc:
            set_role(self.network_note, tone="critical")
            self.network_note.setText(f"Not changed: {exc}")
            return
        set_role(self.network_note, tone="secondary")
        self.refresh_network()
        window = self.window()
        if hasattr(window, "apply_network_policy"):
            window.apply_network_policy()

    def _open_network_log(self) -> None:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        path = network.log_path()
        if not path.exists():
            self.network_note.setText("Nothing logged yet: no network use was allowed or refused.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def _on_author(self) -> None:
        try:
            history.set_author(self.author_edit.text())
        except OSError as exc:
            set_role(self.author_note, tone="critical")
            self.author_note.setText(f"Could not keep the name: {exc}")
            return
        self.author_edit.setText(history.set_author_name())
        set_role(self.author_note, tone="secondary")
        self.author_note.setText(f"Saves are recorded as {history.current_author()}.")

    def _build_reference_data(self) -> None:
        self._row(("tools.reference_data",))

    def _build_firmware(self) -> None:
        from ..fil import compilers

        form = self._form()
        self.compiler_edit = QLineEdit(compilers.chosen_compiler())
        self.compiler_edit.setPlaceholderText("Automatic")
        self.compiler_edit.setToolTip("The path of a C compiler (gcc, clang, cl.exe, zig); empty: automatic")
        self.compiler_edit.setAccessibleName("C compiler")
        self.compiler_edit.editingFinished.connect(self._on_compiler)
        self.compiler_browse = QPushButton("Browse...")
        self.compiler_browse.setToolTip("Choose the compiler's program")
        self.compiler_browse.clicked.connect(self._browse_compiler)
        form.addRow("C compiler", self._holder(self.compiler_edit, self.compiler_browse))
        self.compiler_note = self._note(form)
        row = QHBoxLayout()
        row.setSpacing(SPACE["sm"])
        self.compiler_search_button = QPushButton("Find compilers")
        self.compiler_search_button.setToolTip("List the C compilers of this computer and probe each "
                                               "(compile and link a small C file)")
        self.compiler_search_button.clicked.connect(self._on_compiler_search)
        row.addWidget(self.compiler_search_button)
        self.compiler_status = set_role(QLabel(""), tone="secondary")
        row.addWidget(self.compiler_status)
        row.addStretch(1)
        self._layout.addLayout(row)
        # No button of its own: Find compilers is right above (visual sweep VS-09).
        self.compilers_table = DataTable("No search yet. Find compilers lists the C compilers of this computer "
                                         "and probes each.")
        self._layout.addWidget(self.compilers_table)
        self.compiler_finding = None
        self._compiler_search: _CompilerSearch | None = None

    def _on_compiler(self) -> None:
        from ..fil import compilers

        text = self.compiler_edit.text().strip()
        if text == compilers.chosen_compiler():
            return
        try:
            compilers.set_chosen_compiler(text)
        except OSError as exc:
            set_role(self.compiler_note, tone="critical")
            self.compiler_note.setText(f"Could not keep the choice: {exc}")
            return
        set_role(self.compiler_note, tone="secondary")
        self.compiler_note.setText("Builds use this compiler once it passes the probe. Find compilers probes it."
                                   if text else "Automatic: builds use the first compiler that passes the probe.")

    def _browse_compiler(self) -> None:
        chosen, _ = QFileDialog.getOpenFileName(self, "The C compiler", self.compiler_edit.text())
        if chosen:
            self.compiler_edit.setText(chosen)
            self._on_compiler()

    def _on_compiler_search(self) -> None:
        """Find compilers; while a search runs, the button cancels it."""
        if self._compiler_search is not None:
            self._compiler_search.cancel()
            self.compiler_status.setText("Cancelling...")
            return
        self._on_compiler()  # a path typed but not yet confirmed counts
        search = _CompilerSearch(self.compiler_edit.text().strip())  # no parent (K-44)
        connect_while_alive(search.step, self._compiler_step)
        connect_while_alive(search.found, self._show_compilers)
        connect_while_alive(search.failed, self._compiler_step)
        connect_while_alive(search.finished, self._compiler_search_done)
        self._compiler_search = search
        self.compiler_search_button.setText("Cancel")
        self.compiler_search_button.setToolTip("Stop the search and the compiler that runs")
        self.compiler_status.setText("Looking for C compilers")
        start_detached(search)

    def _compiler_step(self, text: str) -> None:
        self.compiler_status.setText(text)

    def _compiler_search_done(self) -> None:
        self._compiler_search = None  # background_threads lets the worker go
        self.compiler_search_button.setText("Find compilers")
        self.compiler_search_button.setToolTip("List the C compilers of this computer and probe each "
                                               "(compile and link a small C file)")

    def stop_compiler_search(self, timeout_ms: int = 30000) -> None:
        """Cancel a running search and wait for it (the window closes). The
        compiler that runs is stopped, so this takes about
        ``fil.compilers.CANCEL_POLL_S``."""
        if self._compiler_search is not None:
            self._compiler_search.cancel()
            self._compiler_search.wait(timeout_ms)

    def _show_compilers(self, finding) -> None:
        from ..fil.compilers import SOURCE_LABELS

        self.compiler_finding = finding
        rows = []
        for compiler in finding.compilers:
            if compiler.probe is None:
                state, text = "none", "Not probed: not GCC, Clang or zig"
            elif compiler.probe.passed:
                state, text = "passed", f"Passed in {compiler.probe.seconds:.2f} s"
            else:
                state, text = "failed", f"Failed: {compiler.probe.reason}"
            name = compiler.name + ("  (builds)" if compiler is finding.selected else "")
            rows.append(Row([name, SOURCE_LABELS.get(compiler.source, compiler.source), compiler.target or "–",
                             text, " ".join(compiler.command)],
                            tooltips={0: compiler.version_text, _PROBE_COLUMN: " ".join(compiler.probe.command_line)
                                      if compiler.probe else ""},
                            bold=compiler is finding.selected, marks={_PROBE_COLUMN: _PROBE_MARKS[state]}))
        self.compilers_table.empty_label.setText("No C compiler was found on this computer.")
        self.compilers_table.set_table(_COMPILER_HEADERS, rows, stretch=len(_COMPILER_HEADERS) - 1,
                                       code=(2, len(_COMPILER_HEADERS) - 1))
        self.compilers_table.view.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.compilers_table.fit_rows()
        notes = " ".join(finding.notes)
        self.compiler_status.setText(f"{finding.summary} {notes}".strip())

    def _build_layout(self) -> None:
        form = self._form()
        for label, boxes in _LAYOUT_ROWS:
            form.addRow(label, self._holder(*(self._check_box(command_id, text) for command_id, text in boxes),
                                            row=False))
        self._row(("view.reset_layout",))

    def _build_about(self) -> None:
        import spacemissionstudio

        self.version_label = set_role(QLabel(f"SpaceMissionStudio {spacemissionstudio.__version__}"), role="strong")
        self._layout.addWidget(self.version_label)
        self._row(("help.about", "help.disclaimer", "help.licences", "help.manual"))
