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
"""The satellite gallery: every satellite of ``engine.satellite_gallery``
with its picture, for a new spacecraft or in place of one's own.

On the left the pictures, which come from files, so the dialog opens at
once; a filter and the kinds narrow them. On the right what the chosen one
is. For a new spacecraft that is its size, its mass and what it has on
board; for a swap (``spacecraft`` given) a table of every value that
changes, before anything does. Under it stands what the scenario lacks for
the satellite to work, each with a tick to have it set too.

The dialog changes nothing: :attr:`SatelliteGalleryDialog.result_spacecraft`
and :meth:`~SatelliteGalleryDialog.result_setup` are what its button
stands for, and the caller puts them into the scenario."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QDialog, QDialogButtonBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
                               QRadioButton, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..engine import satellite_gallery as gallery
from .theme import SPACE, TOKENS, set_role, ui_font
from .value_sheet import ValueSheet
from .widgets import ComboBox, ScrollBody, paint_picture_ground, set_table_look

CARD_PICTURE = QSize(168, 112)  # [px] a card's picture
DETAIL_PICTURE = QSize(300, 200)  # [px] the chosen satellite's
_KEY = Qt.ItemDataRole.UserRole

NEW_NOTE = ("Sets the 3D model with its mass, center of mass, inertia and surfaces, and everything listed on board. "
            "The orbit, the target it points at and the maneuvers are yours to set. All of it can be edited afterwards.")
BODY_NOTE = "Your sensors, wheels, power, radio and thrusters stay as they are."
EVERYTHING_NOTE = ("The new satellite's devices take the place of yours. What it does not have stays as it is.")
SWAP_NOTE = "The name, the orbit, the pointing and the maneuvers stay. Undo brings the old satellite back."
SOURCE_NOTE = ("These satellites are generic designs made for this app, not models of real satellites, and come without "
               "any warranty. The manual's page Sources lists where their sizes come from.")


def _size(metres) -> str:
    return " × ".join(f"{value:.1f}" for value in metres)


class _Pictures:
    """The stored pictures, read when first drawn, at the screen's pixels."""

    def __init__(self) -> None:
        self._kept: dict[tuple, QPixmap] = {}

    def get(self, key: str, size: QSize, ratio: float) -> QPixmap:
        at = (key, size.width(), ratio)
        if at not in self._kept:
            whole = QPixmap(str(gallery.BY_KEY[key].picture))
            picture = whole.scaled(size * ratio, Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
            picture.setDevicePixelRatio(ratio)
            self._kept[at] = picture
        return self._kept[at]


class _CardDelegate(QStyledItemDelegate):
    """A satellite's card: its picture, its name in up to two lines, its
    mass and the size of its bus. Colours are read when drawn, so a theme
    switch needs nothing else."""

    def __init__(self, pictures: _Pictures, parent: QWidget) -> None:
        super().__init__(parent)
        self._pictures = pictures

    def sizeHint(self, _option, _index) -> QSize:  # noqa: N802 -- Qt API name
        name, fact = QFontMetrics(ui_font("body", "semibold")), QFontMetrics(ui_font("caption"))
        return QSize(CARD_PICTURE.width() + 2 * SPACE["sm"],
                     CARD_PICTURE.height() + 2 * name.lineSpacing() + fact.lineSpacing() + 2 * SPACE["sm"] + SPACE["xs"])

    def paint(self, painter, option, index) -> None:
        item = QStyleOptionViewItem(option)
        self.initStyleOption(item, index)
        item.text = ""
        widget = item.widget
        style = widget.style() if widget is not None else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, item, painter, widget)  # surface, hover, selection
        satellite = gallery.BY_KEY[index.data(_KEY)]
        inside = option.rect.adjusted(SPACE["sm"], SPACE["sm"], -SPACE["sm"], -SPACE["sm"])
        ratio = widget.devicePixelRatioF() if widget is not None else 1.0
        painter.save()
        paint_picture_ground(painter, QRect(inside.topLeft(), CARD_PICTURE))
        painter.drawPixmap(inside.topLeft(), self._pictures.get(satellite.key, CARD_PICTURE, ratio))
        name_font = ui_font("body", "semibold")
        below = QRect(inside.left(), inside.top() + CARD_PICTURE.height() + SPACE["xs"], inside.width(),
                      2 * QFontMetrics(name_font).lineSpacing())
        painter.setFont(name_font)
        painter.setPen(QColor(TOKENS["text.primary"]))
        named = painter.drawText(below, int(Qt.TextFlag.TextWordWrap), satellite.name)
        painter.setFont(ui_font("caption"))
        painter.setPen(QColor(TOKENS["text.secondary"]))
        painter.drawText(QRect(below.left(), named.bottom() + 1, below.width(), inside.bottom() - named.bottom()),
                         Qt.AlignmentFlag.AlignLeft, facts_line(satellite))
        painter.restore()


def facts_line(satellite) -> str:
    """The mass and the size of the bus, as a card says them."""
    return f"{satellite.facts['mass_kg']:.0f} kg, bus {_size(satellite.facts['bus_m'])} m"


class SatelliteGalleryDialog(QDialog):
    """Choose a satellite (module docstring). ``setup`` is the scenario's
    settings; ``spacecraft`` the one to swap, or None for a new one named
    after its satellite, unlike ``names``. ``problem_of(spacecraft,
    setup)`` says what else in the scenario would then not fit, "" when
    nothing."""

    def __init__(self, setup: gallery.Setup, spacecraft=None, names=(), parent: QWidget | None = None,
                 problem_of: Callable[[object, gallery.Setup], str] | None = None) -> None:
        super().__init__(parent)
        self._setup, self._before, self._names, self._problem_of = setup, spacecraft, set(names), problem_of
        self._pictures = _Pictures()
        self._attitude = spacecraft is None and not names  # its tick: on in an empty scenario, else as last set
        self._declined: set[str] = set()  # the other ticks taken away
        self._needs: dict[str, gallery.Need] = {}
        self.result_spacecraft = None
        swap = spacecraft is not None
        self.setWindowTitle(f"Choose another satellite for {spacecraft.name}" if swap else "Choose a satellite")
        self.resize(1160, 780)  # [px]

        layout = QVBoxLayout(self)
        row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter by name, instrument or mass, e.g. \"radar\" or \"150 kg\"")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Filter the satellites")
        self.kind_combo = ComboBox()
        self.kind_combo.setAccessibleName("Kind of satellite")
        self.kind_combo.addItem("All kinds", userData="")
        for kind in gallery.KINDS:
            self.kind_combo.addItem(kind, userData=kind)
        self.count_label = set_role(QLabel(), tone="secondary")
        row.addWidget(self.search, 1)
        row.addWidget(self.kind_combo)
        row.addWidget(self.count_label)
        layout.addLayout(row)

        body = QHBoxLayout()
        body.setSpacing(SPACE["md"])
        self.list_widget = self._build_list()
        body.addWidget(self.list_widget, 1)
        self.none_label = set_role(QLabel("No satellite matches the filter."), tone="secondary")
        self.none_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        body.addWidget(self.none_label, 1)
        self.details = ScrollBody(self._build_details())
        body.addWidget(self.details)
        layout.addLayout(body, 1)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok_button = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok_button.setText("Use this satellite" if swap else "Add spacecraft")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)

        self.search.textChanged.connect(self._fill)
        self.kind_combo.currentIndexChanged.connect(self._fill)
        self.list_widget.currentItemChanged.connect(self._on_satellite)
        self.list_widget.itemActivated.connect(lambda _item: self.accept())
        self.variant_combo.currentIndexChanged.connect(self._refresh)
        self._fill()
        self.search.setFocus()

    # -- building it ----------------------------------------------------------------------------------------------

    def _build_list(self) -> QListWidget:
        view = QListWidget()
        view.setAccessibleName("Satellites")
        view.setViewMode(QListView.ViewMode.IconMode)
        view.setResizeMode(QListView.ResizeMode.Adjust)
        view.setMovement(QListView.Movement.Static)
        view.setUniformItemSizes(True)
        view.setSpacing(SPACE["xs"])
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        view.setItemDelegate(_CardDelegate(self._pictures, view))
        card = CARD_PICTURE.width() + 2 * SPACE["sm"] + 2 * SPACE["xs"]
        view.setMinimumWidth(2 * card + view.verticalScrollBar().sizeHint().width() + 2 * SPACE["sm"])
        return view

    def _build_details(self) -> QWidget:
        panel = QWidget()
        panel.setFixedWidth(DETAIL_PICTURE.width() + 2 * SPACE["md"])
        column = QVBoxLayout(panel)
        column.setContentsMargins(SPACE["md"], 0, SPACE["md"], 0)
        self.picture_label = QLabel()
        self.picture_label.setFixedSize(DETAIL_PICTURE)
        self.name_label = set_role(QLabel(), role="heading")
        self.description_label = QLabel()
        self.variant_combo = ComboBox()
        self.variant_combo.setAccessibleName("Version")
        self.facts_sheet = ValueSheet()
        column.addWidget(self.picture_label)
        for widget in (self.name_label, self.description_label, self.variant_combo, self.facts_sheet):
            column.addWidget(widget)
        self.needs_title = set_role(QLabel("What the scenario needs for it"), role="heading")
        self.needs_box = QVBoxLayout()
        self.problem_label = set_role(QLabel(), status="warning")
        if self._before is None:
            self._add_needs(column)
            self.board_sheet = ValueSheet("On board", empty="Nothing", wrap=True)
            column.addWidget(self.board_sheet)
        else:
            self.facts_sheet.hide()  # the table of what changes says it
            self._build_swap(column)
        self.note_label = set_role(QLabel(NEW_NOTE if self._before is None else SWAP_NOTE), tone="secondary")
        self.source_label = set_role(QLabel(SOURCE_NOTE), role="caption")
        for label in (self.note_label, self.source_label):
            column.addWidget(label)
        for label in (self.name_label, self.description_label, self.problem_label, self.note_label,
                      self.source_label):
            label.setWordWrap(True)
        column.addStretch(1)
        return panel

    def _add_needs(self, column: QVBoxLayout) -> None:
        """What the scenario lacks, over what is or changes: seen without scrolling."""
        column.addWidget(self.needs_title)
        column.addLayout(self.needs_box)
        column.addWidget(self.problem_label)

    def _build_swap(self, column: QVBoxLayout) -> None:
        self.body_radio = QRadioButton("Only its body")
        self.body_radio.setToolTip("The 3D model, the mass, the surfaces and the moving arrays and arms.")
        self.everything_radio = QRadioButton("Its body and everything on board")
        self.everything_radio.setToolTip("Its wheels, sensors, power, radio, data storage and thermal model too.")
        self.body_radio.setChecked(True)
        group = QButtonGroup(self)
        self.choice_note = set_role(QLabel(BODY_NOTE), tone="secondary")
        self.choice_note.setWordWrap(True)
        for radio in (self.body_radio, self.everything_radio):
            group.addButton(radio)
            column.addWidget(radio)
        column.addWidget(self.choice_note)
        self.body_radio.toggled.connect(self._refresh)
        self._add_needs(column)
        column.addWidget(set_role(QLabel("What changes"), role="heading"))
        self.changes_table = QTableWidget(0, 3)
        self.changes_table.setAccessibleName("What changes")
        self.changes_table.setHorizontalHeaderLabels(["Value", "Now", "After"])
        self.changes_table.verticalHeader().hide()
        self.changes_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.changes_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.changes_table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.changes_table.setWordWrap(True)
        header = self.changes_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for section in (1, 2):
            header.setSectionResizeMode(section, QHeaderView.ResizeMode.ResizeToContents)
        set_table_look(self.changes_table)
        self.changes_table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)  # the panel scrolls
        self.changes_table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        column.addWidget(self.changes_table)

    # -- the list -------------------------------------------------------------------------------------------------

    def _fill(self, *_changed) -> None:
        """The satellites that the filter and the kind leave, the chosen one kept when it is among them."""
        words, kind = self.search.text().casefold().split(), self.kind_combo.currentData()
        chosen = self.satellite()
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        for satellite in gallery.SATELLITES:
            text = " ".join((satellite.name, satellite.kind, satellite.description, facts_line(satellite))).casefold()
            if (not kind or satellite.kind == kind) and all(word in text for word in words):
                item = QListWidgetItem(satellite.name)
                item.setData(_KEY, satellite.key)
                item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{satellite.name}, {facts_line(satellite)}")
                item.setToolTip(satellite.description)
                self.list_widget.addItem(item)
                if chosen is satellite:
                    self.list_widget.setCurrentItem(item)
        self.list_widget.blockSignals(False)
        found = self.list_widget.count()
        self.count_label.setText(f"{found} of {len(gallery.SATELLITES)}")
        self.list_widget.setVisible(found > 0)
        self.none_label.setVisible(found == 0)
        if found and self.list_widget.currentItem() is None:
            self.list_widget.setCurrentRow(0)
        elif self.satellite() is not chosen:
            self._on_satellite()

    def satellite(self):
        """The chosen satellite, or None."""
        item = self.list_widget.currentItem()
        return None if item is None else gallery.BY_KEY[item.data(_KEY)]

    def variant(self):
        """The chosen version of the chosen satellite, or None."""
        satellite = self.satellite()
        return None if satellite is None else satellite.variants[max(0, self.variant_combo.currentIndex())]

    def choose(self, key: str, variant: int = 0, everything: bool = False) -> None:
        """Choose the satellite ``key`` as a click on its card does."""
        for row in range(self.list_widget.count()):
            if self.list_widget.item(row).data(_KEY) == key:
                self.list_widget.setCurrentRow(row)
        self.variant_combo.setCurrentIndex(variant)
        if self._before is not None:
            self.everything_radio.setChecked(everything)

    def _on_satellite(self, *_changed) -> None:
        satellite = self.satellite()
        self.details.widget().setVisible(satellite is not None)
        self.ok_button.setEnabled(satellite is not None)
        if satellite is None:
            self.result_spacecraft = None
            return
        self.picture_label.setPixmap(self._pictures.get(satellite.key, DETAIL_PICTURE, self.devicePixelRatioF()))
        self.picture_label.setAccessibleName(f"Picture of {satellite.name}")
        self.name_label.setText(satellite.name)
        self.description_label.setText(satellite.description)
        self.variant_combo.blockSignals(True)
        self.variant_combo.clear()
        for variant in satellite.variants:
            self.variant_combo.addItem(variant.label)
        self.variant_combo.blockSignals(False)
        self.variant_combo.setVisible(len(satellite.variants) > 1)
        self._refresh()
        self.details.verticalScrollBar().setValue(0)

    # -- the chosen one --------------------------------------------------------------------------------------------

    def result_setup(self) -> gallery.Setup:
        """The scenario's settings with what is ticked."""
        wanted = {key for key in self._needs if self._wanted(key)}
        return gallery.set_up(self._setup, wanted, self.variant())

    def _wanted(self, key: str) -> bool:
        return self._attitude if key == gallery.ATTITUDE else key not in self._declined

    def _refresh(self, *_changed) -> None:
        """Make the spacecraft of the choices, and say what it is or changes."""
        satellite, variant = self.satellite(), self.variant()
        if satellite is None:
            return
        self._needs = gallery.attitude_need(variant, self._setup)
        setup = gallery.set_up(self._setup, self._needs if self._attitude else (), variant)
        if self._before is None:
            made = gallery.new_spacecraft(variant, self._free_name(satellite.key), orbit_only=setup.orbit_only)
            self.board_sheet.set_rows([(name, text, "") for name, text in gallery.on_board(made)])
        else:
            everything = self.everything_radio.isChecked()
            made = gallery.swapped(self._before, variant, everything=everything, orbit_only=setup.orbit_only)
            self.choice_note.setText(EVERYTHING_NOTE if everything else BODY_NOTE)
            self._show_changes(gallery.changes(self._before, made))
        self.result_spacecraft = made
        self.facts_sheet.set_rows([
            ("Mass", f"{made.dry_mass_kg:.4g}", "kg"), ("Size, arrays open", _size(satellite.facts["size_m"]), "m"),
            ("Bus", _size(satellite.facts["bus_m"]), "m"), ("3D model", str(len(made.model.parts)), "parts")])
        self._needs |= gallery.needs(variant, made, setup)
        self._show_needs()
        if self._before is None:
            off = gallery.ATTITUDE in self._needs and not self._attitude
            self.board_sheet.empty_label.setText("Nothing: the scenario simulates the orbit only." if off else
                                                 "Nothing: its example simulates the orbit only.")

    def _free_name(self, name: str) -> str:
        free, n = name, 1
        while free in self._names:
            n += 1
            free = f"{name}-{n}"
        return free

    def _show_changes(self, changes: list) -> None:
        table = self.changes_table
        table.setRowCount(len(changes))
        for row, change in enumerate(changes):
            name = f"{change.name} [{change.unit}]" if change.unit else change.name
            for column, text in enumerate((name, change.before, change.after)):
                table.setItem(row, column, QTableWidgetItem(text))
        table.resizeRowsToContents()
        table.setFixedHeight(table.horizontalHeader().sizeHint().height() + table.verticalHeader().length()
                             + 2 * table.frameWidth())

    def _show_needs(self) -> None:
        while self.needs_box.count():
            widget = self.needs_box.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        for key, need in self._needs.items():
            box = QCheckBox(need.label)
            box.setObjectName(f"need-{key}")
            box.setChecked(self._wanted(key))
            box.toggled.connect(lambda on, key=key: self._on_need(key, on))
            why = set_role(QLabel(need.why), role="caption")
            why.setWordWrap(True)
            self.needs_box.addWidget(box)
            self.needs_box.addWidget(why)
        self.needs_title.setVisible(bool(self._needs))
        self._show_problem()

    def _on_need(self, key: str, on: bool) -> None:
        if key == gallery.ATTITUDE:
            self._attitude = on
            self._refresh()  # another satellite: with or without what needs the attitude
            return
        (self._declined.discard if on else self._declined.add)(key)
        self._show_problem()

    def _show_problem(self) -> None:
        problem = self._problem_of(self.result_spacecraft, self.result_setup()) if self._problem_of else ""
        self.problem_label.setText(f"The scenario then has a problem to solve: {problem}")
        self.problem_label.setVisible(bool(problem))
