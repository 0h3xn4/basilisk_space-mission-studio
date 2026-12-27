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
"""Comms › Eb/N0 and attenuation (System Budget Studio merge phase 3,
decision B-37): the tables of a spacecraft's downlink
(``budgets.link_tables``) and the entry of each that its link budgets use.

* **Required Eb/N0**: the number of the RF link, or a row of the table
  below; **Add published values** fills the table
  (``engine.link_tables.reference_rows``).
* **Path attenuation**: nothing, or a table of loss over elevation.

The page edits a copy of the spacecraft's ``budgets`` and hands it over
(:attr:`LinkTablesPage.budgets_edited`), as the pointing budget's page
does. The calculations are in ``engine.link_budget`` and
``engine.link_tables``."""

from __future__ import annotations

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFormLayout, QLabel, QSplitter, QStackedWidget, QVBoxLayout, QWidget

from ..engine import link_tables
from ..schema.budgets import (
    ERROR_KINDS,
    AttenuationTableConfig,
    BudgetsConfig,
    EbnoRequirementConfig,
    LinkTablesConfig,
    SourcedValue,
)
from .budgets_area import Column, EditableTable, clone, number_text, unique_name, with_source, with_value
from .field_paths import own_tag, scope, tag, tag_fields
from .theme import SPACE, icon, set_role
from .widgets import ComboBox, EmptyState
from .workspace_kit import SpacecraftPicker

_NEW_SOURCE = "TBD"  # a new entry's source: a placeholder until the user gives one
_GHZ = 1.0e9  # [Hz]
_INTRO = ("The Eb/N0 the downlink needs and the loss on its path. The choices below go into every link budget of this "
          "spacecraft's downlink: the run, the operations plan and Comms › Link budget.")


class LinkTablesPage(QWidget):
    """The page (module docstring), filled from the scenario while shown."""

    budgets_edited = Signal(str, object)  # (spacecraft, its budgets section with the edit)
    radio_requested = Signal(str)  # no downlink: open the spacecraft's radio

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._draft = None
        self._stale = False
        self._section: BudgetsConfig | None = None  # the page's own copy
        self._name = ""
        self._shown_name = ""  # the spacecraft whose tables the grids show
        self._own_ebno_db = 0.0  # [dB] the RF link's own required Eb/N0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.picker = SpacecraftPicker("The spacecraft whose downlink the page shows")
        layout.addWidget(self.picker)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No downlink", "", "Edit radio and data")
        self.empty_state.button.clicked.connect(lambda: self.radio_requested.emit(self._name))
        self.stack.addWidget(self.empty_state)
        layout.addWidget(self.stack, 1)
        self.editor = QWidget()
        editor = QVBoxLayout(self.editor)
        editor.setContentsMargins(0, 0, 0, 0)
        editor.setSpacing(SPACE["sm"])
        intro = set_role(QLabel(_INTRO), tone="secondary")
        intro.setWordWrap(True)
        editor.addWidget(intro)
        self.ebn0_combo, self.attenuation_combo = ComboBox(), ComboBox()
        self.ebn0_combo.setToolTip("The Eb/N0 the link budgets of the downlink need: the RF link's own number, or a "
                                   "row of the table below")
        self.attenuation_combo.setToolTip("The table whose loss at the station's elevation the downlink takes, on top "
                                          "of the free-space loss and of the atmospheric model")
        form = QFormLayout()
        form.setSpacing(SPACE["sm"])
        for label, combo in (("Required Eb/N0", self.ebn0_combo), ("Path attenuation", self.attenuation_combo)):
            combo.setAccessibleName(label)
            combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
            form.addRow(label, combo)
        editor.addLayout(form)
        self.add_ebn0_action = self._action("Add Eb/N0 row", "file-plus", self.add_ebn0)
        self.published_action = self._action("Add published values", "book-open", self.add_published)
        self.published_action.setToolTip("Add the values of ECSS-E-ST-50-01C, of JPL's LDPC codes and of uncoded BPSK "
                                         "that the table does not have yet")
        self.remove_ebn0_action = self._action("Remove Eb/N0 row", "circle-minus", self.remove_ebn0)
        self.ebn0_table = EditableTable(
            "Eb/N0 for an error rate", "No Eb/N0 value yet",
            "Add published values gives the common codes, each with its source.", self.published_action,
            (self.published_action, self.add_ebn0_action, self.remove_ebn0_action), icon_only=False)
        self.add_table_action = self._action("Add attenuation table", "file-plus", self.add_table)
        self.remove_table_action = self._action("Remove attenuation table", "circle-minus", self.remove_table)
        self.tables_table = EditableTable(
            "Attenuation tables", "No attenuation table yet",
            "A table gives the loss on the path at each elevation, from a measurement or a standard.",
            self.add_table_action, (self.add_table_action, self.remove_table_action))
        self.add_row_action = self._action("Add elevation", "file-plus", self.add_row)
        self.remove_row_action = self._action("Remove elevation", "circle-minus", self.remove_row)
        self.rows_table = EditableTable("Loss over elevation", "No row", "Add an elevation and its loss.",
                                        self.add_row_action, (self.add_row_action, self.remove_row_action))
        lower = QSplitter(Qt.Orientation.Horizontal)
        lower.setChildrenCollapsible(False)
        lower.addWidget(self.tables_table)
        lower.addWidget(self.rows_table)
        lower.setStretchFactor(0, 2)
        lower.setStretchFactor(1, 1)
        splitter = QSplitter(Qt.Orientation.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.ebn0_table)
        splitter.addWidget(lower)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        editor.addWidget(splitter, 1)
        self.stack.addWidget(self.editor)
        # Each table and choice's place in the spacecraft's budgets (gui.field_paths); this page is the scope
        # spacecraft[i].budgets of the spacecraft it shows (refresh), and _show_rows tags the rows of a table.
        tag_fields(self, {"ebn0_combo": "link_tables.use_ebn0", "attenuation_combo": "link_tables.use_attenuation",
                          "ebn0_table": "link_tables.ebn0", "tables_table": "link_tables.attenuation"})
        for table in (self.ebn0_table, self.tables_table):  # a table's empty state adds to its table
            tag(table.empty.button, own_tag(table))
        self.picker.picked_changed.connect(lambda _name: self.refresh())
        self.ebn0_table.model.edited.connect(self._commit)
        self.tables_table.model.edited.connect(self._commit)
        self.rows_table.model.edited.connect(self._on_rows_edited)
        self.tables_table.view.selectionModel().currentRowChanged.connect(lambda *_index: self._show_rows())
        self.ebn0_combo.currentIndexChanged.connect(lambda _index: self._choose("use_ebn0", self.ebn0_combo))
        self.attenuation_combo.currentIndexChanged.connect(
            lambda _index: self._choose("use_attenuation", self.attenuation_combo))

    def _action(self, text: str, icon_name: str, handler) -> QAction:
        action = QAction(icon(icon_name, "text.secondary"), text, self)
        action.setToolTip(text)
        action.triggered.connect(handler)
        return action

    # -- what is shown ----------------------------------------------------------------------------------------------

    def set_scenario(self, draft) -> None:
        """``draft``: the scenario as edited, valid or not; None: none open."""
        self._draft = draft
        self.picker.update_names([sc.name for sc in draft.spacecraft] if draft is not None else [])
        self.refresh()

    def show_spacecraft(self, name: str) -> None:
        self.picker.pick(name)

    def refresh(self) -> None:
        """The page from the scenario; when it shows, if it is hidden."""
        if not self.isVisibleTo(self.window()):
            self._stale = True
            return
        self._stale = False
        name = self.picker.picked()
        sc = next((sc for sc in self._draft.spacecraft if sc.name == name), None) if self._draft is not None else None
        self._name = name if sc is not None else ""
        names = [craft.name for craft in self._draft.spacecraft] if self._draft is not None else []
        scope(self, f"spacecraft[{names.index(name)}].budgets" if name in names else "")
        if sc is None or sc.rf_link is None:
            self._section = None
            self.empty_state.set_text(*(
                ("No spacecraft", "Add a spacecraft in Scenario › Spacecraft first.") if sc is None else
                ("No downlink", f"{name} has no RF link, so it has no link budget.", "Edit radio and data")))
            self.stack.setCurrentWidget(self.empty_state)
            return
        section = clone(sc.budgets) if sc.budgets is not None else BudgetsConfig()
        if section.link_tables is None:
            section.link_tables = LinkTablesConfig()
        self._own_ebno_db = sc.rf_link.required_ebno_db
        self.stack.setCurrentWidget(self.editor)
        if section != self._section or self._shown_name != name:  # else the edit just made: the grids keep their place
            self._section, self._shown_name = section, name
            self._show_tables()
        self._show_choices()

    def _show_tables(self) -> None:
        tables = self.tables()
        self.ebn0_table.set_rows(tables.ebn0, self._ebn0_columns())
        self.tables_table.set_rows(tables.attenuation, self._table_columns())
        if tables.attenuation and self.tables_table.current_row() is None:
            self.tables_table.select_row(0)
        self._show_rows()

    def _show_choices(self) -> None:
        tables = self.tables()
        self._fill(self.ebn0_combo, f"RF link: {number_text(self._own_ebno_db)} dB", tables.use_ebn0,
                   [(row.name, f"{row.name}: {number_text(row.required_ebno_db.value)} dB") for row in tables.ebn0
                    if not row.required_ebno_db.placeholder])
        self._fill(self.attenuation_combo, "None", tables.use_attenuation,
                   [(table.name, table.name) for table in tables.attenuation if not table.placeholder])

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        if self._stale:
            self.refresh()

    def tables(self) -> LinkTablesConfig:
        return self._section.link_tables

    @staticmethod
    def _fill(combo, default: str, chosen: str, entries) -> None:
        """The choices of ``combo``; a chosen entry that cannot be used
        (Problems says why) stays, so the list does not change the choice."""
        with QSignalBlocker(combo):
            combo.clear()
            combo.addItem(default, "")
            for name, text in entries:
                combo.addItem(text, name)
            if combo.findData(chosen) < 0:
                combo.addItem(f"{chosen} (not usable)", chosen)
            combo.setCurrentIndex(combo.findData(chosen))

    def _ebn0_columns(self) -> list[Column]:
        return [
            Column("Name", lambda r: r.name, lambda r, v: self._rename(r, v, "use_ebn0")),
            Column("Modulation", lambda r: r.modulation, lambda r, v: setattr(r, "modulation", v)),
            Column("Coding", lambda r: r.coding, lambda r, v: setattr(r, "coding", v)),
            Column("Error rate", lambda r: r.error_rate, self._put_error_rate, "number"),
            Column("Kind", lambda r: r.error_kind, lambda r, v: setattr(r, "error_kind", v), "choice",
                   lambda _r: list(ERROR_KINDS), tip="ber: bits in error; fer: frames (codewords) in error"),
            Column("Eb/N0 [dB]", lambda r: r.required_ebno_db.value, self._put_ebn0, "number",
                   placeholder=lambda r: r.required_ebno_db.placeholder,
                   tip="Energy per information bit over the noise density: the RF link's data rate is the "
                       "information rate, without the code's own bits"),
            Column("Source", lambda r: r.required_ebno_db.source, self._put_ebn0_source,
                   tip='Where the number comes from; "TBD" marks a placeholder'),
        ]

    def _table_columns(self) -> list[Column]:
        return [
            Column("Name", lambda t: t.name, lambda t, v: self._rename(t, v, "use_attenuation")),
            Column("Frequency [GHz]", lambda t: None if t.frequency_hz is None else t.frequency_hz / _GHZ,
                   lambda t, v: setattr(t, "frequency_hz", None if v is None else v * _GHZ), "number",
                   empty="not stated", tip="The frequency the losses are for"),
            Column("With gases", lambda t: t.includes_gases, lambda t, v: setattr(t, "includes_gases", bool(v)),
                   "check", tip="The losses include the atmospheric gases: the atmospheric model must be off, or the "
                                "gases count twice"),
            Column("Source", lambda t: t.source, lambda t, v: setattr(t, "source", v or _NEW_SOURCE),
                   placeholder=lambda t: t.source == _NEW_SOURCE,
                   tip='Where the losses come from; "TBD" marks a placeholder'),
        ]

    def _picked_table(self) -> AttenuationTableConfig | None:
        row = self.tables_table.current_row()
        tables = self.tables().attenuation if self._section is not None else []
        return tables[row] if row is not None and row < len(tables) else None

    def _show_rows(self) -> None:
        table = self._picked_table()
        self.rows_table.setVisible(table is not None)
        if table is None:
            return
        rows_path = f"link_tables.attenuation[{self.tables_table.current_row()}].rows"
        for widget in (self.rows_table, self.rows_table.empty.button):
            tag(widget, rows_path)
        self.rows_table.title_label.setText(f"Loss over elevation: {table.name}")
        self.rows_table.set_rows(table.rows, [
            Column("Elevation [deg]", lambda r: r[0], lambda r, v: self._put_cell(r, 0, v), "number"),
            Column("Loss [dB]", lambda r: r[1], lambda r, v: self._put_cell(r, 1, v), "number")])

    # -- edits ------------------------------------------------------------------------------------------------------

    def _rename(self, entry, name: str, use: str) -> None:
        """The entry's new name; the downlink's choice follows."""
        if getattr(self.tables(), use) == entry.name:
            setattr(self.tables(), use, name)
        entry.name = name

    @staticmethod
    def _put_error_rate(row: EbnoRequirementConfig, number) -> None:
        if number is not None:
            row.error_rate = number

    @staticmethod
    def _put_ebn0(row: EbnoRequirementConfig, number) -> None:
        row.required_ebno_db = with_value(row.required_ebno_db, number) or row.required_ebno_db

    @staticmethod
    def _put_ebn0_source(row: EbnoRequirementConfig, source: str) -> None:
        row.required_ebno_db = with_source(row.required_ebno_db, source) or row.required_ebno_db

    @staticmethod
    def _put_cell(row: list, column: int, number) -> None:
        if number is not None:
            row[column] = number

    def _on_rows_edited(self) -> None:
        rows = self._picked_table().rows
        if rows != sorted(rows, key=lambda row: row[0]):  # the elevations rise, whatever the order typed
            rows.sort(key=lambda row: row[0])
            QTimer.singleShot(0, self, self._show_rows)  # after the grid has finished the edit
        self._commit()

    def _choose(self, use: str, combo) -> None:
        if self._section is not None and combo.currentData() != getattr(self.tables(), use):
            setattr(self.tables(), use, combo.currentData() or "")
            self._commit()

    def add_published(self) -> None:
        """The published values the table does not have, by name."""
        names = {row.name for row in self.tables().ebn0}
        self.tables().ebn0 += [row for row in link_tables.reference_rows() if row.name not in names]
        self._commit_shown()

    def add_ebn0(self) -> None:
        rows = self.tables().ebn0
        rows.append(EbnoRequirementConfig(unique_name("Eb/N0", [row.name for row in rows]), "BPSK", "none", 1.0e-5,
                                          SourcedValue(None, _NEW_SOURCE)))
        self._commit_shown()

    def remove_ebn0(self) -> None:
        self._remove(self.ebn0_table, self.tables().ebn0, "use_ebn0")

    def add_table(self) -> None:
        tables = self.tables().attenuation
        tables.append(AttenuationTableConfig(unique_name("attenuation", [table.name for table in tables]),
                                             _NEW_SOURCE))
        self._commit_shown()

    def remove_table(self) -> None:
        self._remove(self.tables_table, self.tables().attenuation, "use_attenuation")

    def _remove(self, view: EditableTable, entries: list, use: str) -> None:
        """The entry picked in ``view``; one the downlink uses is no longer chosen."""
        row = view.current_row()
        if row is None or row >= len(entries):
            return
        if entries.pop(row).name == getattr(self.tables(), use):
            setattr(self.tables(), use, "")
        self._commit_shown()

    def add_row(self) -> None:
        """A row above the last one: 10 deg first, then half of what is left to 90 deg."""
        rows = self._picked_table().rows
        if rows and rows[-1][0] >= 90.0:
            low = rows[-2][0] if len(rows) > 1 else 0.0
            rows.insert(len(rows) - 1, [0.5 * (low + rows[-1][0]), rows[-1][1]])
        else:
            rows.append([0.5 * (rows[-1][0] + 90.0) if rows else 10.0, rows[-1][1] if rows else 0.0])
        self._commit_shown()

    def remove_row(self) -> None:
        table, row = self._picked_table(), self.rows_table.current_row()
        if table is not None and row is not None and row < len(table.rows):
            del table.rows[row]
            self._commit_shown()

    def _commit_shown(self) -> None:
        """An entry added or removed: the grids show it, then :meth:`_commit`."""
        self._show_tables()
        self._commit()

    def _commit(self) -> None:
        """The edit into the scenario; tables with nothing in them leave no trace."""
        self._show_choices()
        section = clone(self._section)
        if section.link_tables == LinkTablesConfig():
            section.link_tables = None
        self.budgets_edited.emit(self._name, None if section == BudgetsConfig() else section)
