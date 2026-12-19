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
"""The Spacecraft model area (workspaces review 2026-12, slice M-2,
finding WK-06): the 3D model editor as pages of the main window, with the
side list of :mod:`gui.workspace_area` (the Thermal and Software areas'
design).

* **Parts**: the parts, the selected part's form and the 3D view, with the
  editor's header strip (the totals and what Apply writes).
* **Mass properties** to **Use**: the editor's tabs
  (:data:`.model_editor_dialog.TAB_TITLES`), one page each. The 3D view
  stays above the tab, so a stowed pose, a mount or a measurement shows
  as it is edited.

It is the same editor as the window of Tools › 3D Model...
(:class:`.model_editor_dialog.ModelEditorDialog`), embedded: one editor
per spacecraft, wherever it shows. It edits a copy of the spacecraft's
model, so "Apply to <spacecraft>" writes it into the scenario (Undo, the
Problems panel) and "Discard changes" goes back to the scenario's model,
as OK and Cancel do in the window. The spacecraft list
(``SpacecraftListWidget``) still owns every editor: it opens them, applies
them, follows a rename and closes them with the scenario. A spacecraft
whose editor is open in a window of its own says so here, with "Move it
here"; "Open in own window" moves an editor here into a window.

The editor is made when its page shows (design rule 6: heavy views
lazily), and the editors of the spacecraft picked before stay, with
their changes, until they are applied or discarded.
"""

from __future__ import annotations

import shiboken6
from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QStackedWidget, QVBoxLayout, QWidget

from .model_editor_dialog import TAB_TITLES, shown_in
from .theme import SPACE
from .widgets import ComboBox, EmptyState, set_off_reason
from .workspace_area import Workspace

AREA_TITLE = "Spacecraft model"
PARTS_PAGE = "Parts"


def _alive(widget) -> bool:
    """A Qt object whose C++ side still exists."""
    return widget is not None and shiboken6.isValid(widget)


class ModelEditorPage(QWidget):
    """The picked spacecraft's 3D model editor, embedded, under a
    spacecraft picker; or why there is none (no spacecraft, or its editor
    is open in a window of its own). :meth:`set_spacecraft_list` gives the
    owner of the editors."""

    editor_changed = Signal(object)  # the editor shown now, or None
    shown_requested = Signal()  # an editor here was asked to show (Tools › 3D Model..., a Problems entry)
    add_spacecraft_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._spacecraft_list = None
        self._names: list[str] = []
        self._opening = False  # this page opens an editor: it is shown already
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        header = QHBoxLayout()
        header.setSpacing(SPACE["sm"])
        self.spacecraft_label = QLabel("Spacecraft")
        header.addWidget(self.spacecraft_label)
        self.spacecraft_combo = ComboBox()
        self.spacecraft_combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToContents)
        self.spacecraft_combo.setToolTip("The spacecraft whose 3D model these pages edit")
        self.spacecraft_label.setBuddy(self.spacecraft_combo)
        self.spacecraft_combo.currentTextChanged.connect(self._on_picked)
        header.addWidget(self.spacecraft_combo)
        header.addStretch(1)
        layout.addLayout(header)
        self.stack = QStackedWidget()
        self.empty_state = EmptyState("No spacecraft", "Add a spacecraft in Scenario › Spacecraft, then build its "
                                      "3D model here.", "Add a spacecraft")
        self.empty_state.button.setToolTip("Scenario › Spacecraft: add one there")
        self.empty_state.button.clicked.connect(self.add_spacecraft_requested)
        self.stack.addWidget(self.empty_state)
        self.window_state = EmptyState("Open in its own window", "", "Move it here")
        self.window_state.button.setToolTip("Show the 3D model on these pages, with the changes not yet applied")
        self.window_state.button.clicked.connect(self.move_here)
        self.stack.addWidget(self.window_state)
        layout.addWidget(self.stack, 1)
        self._refresh_timer = QTimer(self)  # the page's own: a pending call never keeps the window alive
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(0)
        self._refresh_timer.timeout.connect(self.refresh)
        self._set_names([])

    # -- the spacecraft ------------------------------------------------------------------------------------------

    def set_spacecraft_list(self, spacecraft_list) -> None:
        """The owner of the editors (``SpacecraftListWidget``): its
        spacecraft are the picker's, its ``open_model_editor`` opens them."""
        self._spacecraft_list = spacecraft_list
        spacecraft_list.changed.connect(self.refresh_later)
        spacecraft_list.reloaded.connect(self.refresh_later)
        self.refresh()

    def names(self) -> list[str]:
        return list(self._names)

    def picked(self) -> str:
        return self.spacecraft_combo.currentText()

    def pick(self, name: str) -> None:
        """Show spacecraft ``name``'s model (its editor opens if the page shows)."""
        if name in self._names:
            self.spacecraft_combo.setCurrentIndex(self._names.index(name))

    def _set_names(self, names: list[str]) -> None:
        """The scenario's spacecraft; the one picked stays when it is there
        (renamed: the one at its place)."""
        picked, old = self.picked(), self._names
        if picked not in names and picked in old and len(names) == len(old):
            picked = names[old.index(picked)]
        self._names = list(names)
        combo = self.spacecraft_combo
        combo.blockSignals(True)
        combo.clear()
        combo.addItems(names)
        if names:
            combo.setCurrentIndex(names.index(picked) if picked in names else 0)
        combo.blockSignals(False)
        set_off_reason(combo, len(names) > 1, "The scenario has one spacecraft." if names else
                       "Off: the scenario has no spacecraft.")

    def refresh_later(self) -> None:
        """:meth:`refresh` once the change being made is complete."""
        self._refresh_timer.start()

    def refresh(self) -> None:
        """The picker from the scenario's spacecraft, and the page for the
        one picked. An editor here whose spacecraft is gone is discarded:
        its model has nowhere to go."""
        names = [config.name for config in self._spacecraft_list.to_list()] if self._spacecraft_list else []
        self._set_names(names)
        for editor in self.editors():
            if editor.spacecraft_name not in names:
                editor.discard()
        self._show_picked()

    def editors(self) -> list:
        """The editors embedded here (each spacecraft picked keeps its own)."""
        return [widget for widget in (self.stack.widget(i) for i in range(self.stack.count()))
                if getattr(widget, "host", None) is self]

    def editor(self):
        """The editor shown now, or None."""
        widget = self.stack.currentWidget()
        return widget if getattr(widget, "host", None) is self else None

    def _owned_editor(self, name: str):
        """Spacecraft ``name``'s open editor, here or in a window of its own."""
        if self._spacecraft_list is None:
            return None
        return next((editor for editor in self._spacecraft_list.model_editors()
                     if _alive(editor) and editor.spacecraft_name == name), None)

    def _show_picked(self) -> None:
        """The picked spacecraft's editor; opened now if the page shows (a
        later show opens it otherwise)."""
        name = self.picked()
        if not name:
            self._show(self.empty_state)
            return
        editor = self._owned_editor(name)
        if editor is not None and editor.host is self:
            self._show(editor)
        elif editor is not None:
            self.window_state.text_label.setText(f"The 3D model of {name} is open in a window of its own. Move it "
                                                 "here to edit it on these pages.")
            self._show(self.window_state)
        elif self.isVisible():
            self._open(name)

    def _open(self, name: str) -> None:
        """Open spacecraft ``name``'s editor through its owner, here."""
        self._opening = True
        try:
            with shown_in(self):
                self._spacecraft_list.open_model_editor(self._names.index(name))
        finally:
            self._opening = False

    def move_here(self) -> None:
        """The picked spacecraft's editor, open in a window of its own, onto
        these pages, with its changes."""
        name = self.picked()
        if name and self._owned_editor(name) is not None:
            self._open(name)

    def _show(self, widget: QWidget) -> None:
        self.stack.setCurrentWidget(widget)
        self.editor_changed.emit(self.editor())

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh_later()  # the editor of the spacecraft picked, made now that it shows

    def _on_picked(self, _name: str) -> None:
        self._show_picked()

    # -- the editors' host (model_editor_dialog.ModelEditorDialog.embed) ---------------------------------------------

    def take_editor(self, editor) -> None:
        """Show ``editor`` here (it was asked to show while embedded, or
        while this page opened it): embedded the first time."""
        if editor.host is not self:
            editor.embed(self)
            self.stack.addWidget(editor)
            editor.finished.connect(self._on_editor_finished)
        if editor.spacecraft_name in self._names and self.picked() != editor.spacecraft_name:
            self.spacecraft_combo.blockSignals(True)
            self.spacecraft_combo.setCurrentIndex(self._names.index(editor.spacecraft_name))
            self.spacecraft_combo.blockSignals(False)
        self._show(editor)
        if not self._opening:
            self.shown_requested.emit()

    def release_editor(self, editor) -> None:
        """``editor`` goes to a window of its own (Open in own window)."""
        self.stack.removeWidget(editor)
        self._show_picked()

    def editor_renamed(self, _editor) -> None:
        """An editor's spacecraft was renamed: the picker follows."""
        self.refresh_later()

    def _on_editor_finished(self, _result: int) -> None:
        """Applied or discarded (or closed with the scenario): the page
        shows the spacecraft's model as the scenario has it now."""
        editor = self.sender()
        if _alive(editor) and self.stack.indexOf(editor) >= 0:
            self.stack.removeWidget(editor)
        self.editor_changed.emit(self.editor())
        self.refresh_later()  # a fresh editor of the scenario's model, once the owner has applied or forgotten it


class ModelWorkspace(Workspace):
    """The Spacecraft model area's pages (see the module's docstring)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(AREA_TITLE, parent)
        self.editor_page = ModelEditorPage()
        self.parts_item = self.add_tabs_page(PARTS_PAGE, self.editor_page, None, keys=[])
        self.tab_items = {title: self.add_tab_node(title, self.editor_page, title) for title in TAB_TITLES}
        self.editor_page.editor_changed.connect(self._on_editor_changed)
        self.tree.currentItemChanged.connect(lambda *_args: self._lay_out())

    def set_spacecraft_list(self, spacecraft_list) -> None:
        self.editor_page.set_spacecraft_list(spacecraft_list)

    def editor(self):
        """The editor the pages show now, or None."""
        return self.editor_page.editor()

    def show_parts(self) -> None:
        self.tree.setCurrentItem(self.parts_item)

    def show_tab(self, title: str) -> None:
        """The page of the editor's tab ``title``."""
        self.tree.setCurrentItem(self.tab_items[title])

    def _on_editor_changed(self, editor) -> None:
        self.set_tabs(self.editor_page, editor.bottom_tabs if editor is not None else None)
        if editor is not None:  # it opens on the tab of the page picked
            key = self.section_key(self.tree.currentItem()) if self.tree.currentItem() is not None else None
            if key in TAB_TITLES:
                editor.bottom_tabs.setCurrentIndex(TAB_TITLES.index(key))
        self._lay_out()

    def _lay_out(self) -> None:
        """On Parts the editor's tabs give their height to the parts, the
        form and the view; on a tab's page the tab shows under the view."""
        editor = self.editor()
        if editor is not None:
            editor.set_tabs_shown(self.tree.currentItem() is not self.parts_item)
