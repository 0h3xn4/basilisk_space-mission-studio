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
"""The Spacecraft model area (workspaces review 2026-12, slices M-2 and
M-1, finding WK-06): the 3D model editor as pages of the main window, with
the side list of :mod:`gui.workspace_area` (the Thermal and Software areas'
design), and the model's budgets and checks.

* **Overview** (slice M-1): a row per spacecraft with its model's state
  ("Modelled", "No model", "Model problems"), its parts, the mass and the
  centre of mass the model gives, its facets, whether the spacecraft's
  values match the model, and whether the stowed spacecraft fits its
  launcher. **Open 3D model** opens the picked spacecraft's model on the
  Parts page.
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

* **Equipment list** and **Mass budget** (slice M-1): the Budgets area's
  Equipment and Mass pages (:class:`.budgets_area.EquipmentPage`,
  :class:`.budgets_area.MassPage`), moved here, each under a spacecraft
  picker. Their edits go into the scenario as before
  (``MainWindow._on_budgets_edited``: saved, undone, checked).
* **Design checks** (slice M-1): the Run area's Design Checks page
  (:class:`.design_checks_widget.DesignChecksWidget`), moved here
  (:meth:`ModelWorkspace.add_checks_page`).

* **Mass and drag** (slice M-3): the spacecraft form's Mass and drag
  section, borrowed (:class:`.workspace_kit.SectionBorrower`), so an edit
  there is an edit of the scenario.
* **Results** (slice M-4): the model analyses' surface exposure and
  brightness tables of the run shown, fed as Results › Model Analyses is.

The pages fill from the scenario only while they are shown, so an edit
elsewhere costs the area nothing (as the Budgets area, decision B-23). The
spacecraft picked on one page is picked on the others.
"""

from __future__ import annotations

import functools
import math
from types import SimpleNamespace

import shiboken6
from PySide6.QtCore import QTimer, Signal
from PySide6.QtGui import QAction, QGuiApplication
from PySide6.QtWidgets import QHBoxLayout, QLabel, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from .budgets_area import EditableTable, EquipmentPage, MassPage, new_section
from .data_table import Row
from .feedback import show_toast
from .field_paths import own_tag, scope, tag, tag_fields
from .model_editor_dialog import TAB_TITLES, shown_in
from .theme import SPACE, icon
from .widgets import ComboBox, EmptyState, set_off_reason
from .workspace_area import Workspace
from .workspace_kit import BorrowedSectionPage, OverviewPage, SectionBorrower, SpacecraftPicker, state_row

AREA_ID = "model"
AREA_TITLE = "Spacecraft model"
OVERVIEW_PAGE = "Overview"
PARTS_PAGE = "Parts"
MASS_DRAG_PAGE = "Mass and drag"  # the spacecraft form's section (W0-1) of the same name, borrowed (M-3)
EQUIPMENT_PAGE = "Equipment list"
MASS_PAGE = "Mass budget"
CHECKS_PAGE = "Design checks"
RESULTS_PAGE = "Results"
RESULT_TABLES = ("surface_exposure", "brightness")  # the model analyses' tables of the model (WK-09)

# The states of a spacecraft's model, as the Overview says them.
MODELLED, NO_MODEL, MODEL_PROBLEMS = "Modelled", "No model", "Model problems"
_HEADERS = ("Spacecraft", "State", "Parts", "Model mass [kg]", "Centre of mass [cm]", "Facets", "Spacecraft values",
            "Launcher")
_NUMERIC = (2, 3, 4, 5)
_VALUES_COLUMN, _LAUNCHER_COLUMN = 6, 7
_MARKS = {
    "ok": ("circle-check", "status.normal", "status.normal.text"),
    "bad": ("octagon-alert", "status.critical", "status.critical.text"),
}
# The spacecraft fields that applying a model writes (model3d.applied_values), as the Overview names them.
_FIELD_WORDS = {"dry_mass_kg": "dry mass", "center_of_mass_b_m": "centre of mass", "inertia_kg_m2": "inertia",
                "facets": "facets"}
_PROBLEMS_TEXT = "The scenario has problems. Fix them first: they are listed in the Problems panel (Ctrl+J)."
_NO_SPACECRAFT_TEXT = "The scenario has no spacecraft. Add one in Scenario › Spacecraft."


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


# -- Overview (slice M-1) ----------------------------------------------------------------------------------------------


def values_text(stale: list[str], applies: bool) -> tuple[str, str]:
    """Whether a spacecraft's values match its model, as the Overview says
    it, and its mark ("ok", "bad", or "" for no mark): ``stale`` the fields
    that differ (``model3d.stale_fields``), ``applies`` the model writes
    some field (its Use tab)."""
    if not applies:
        return "Not applied", ""
    if stale:
        return "Differ: " + ", ".join(_FIELD_WORDS.get(name, name) for name in stale), "bad"
    return "Match", "ok"


def launcher_text(check) -> tuple[str, str]:
    """The launcher check (``analyses.launcher.LauncherCheck``, None for no
    launcher set) as the Overview says it, and its mark."""
    if check is None:
        return "No launcher", ""
    outside, over = len(check.protrusions), check.limit_problems()
    if outside:
        return f"Outside: {outside} part{'s' if outside != 1 else ''}", "bad"
    if over:
        return f"Over limits: {len(over)}", "bad"
    return "Fits", "ok"


def model_rows(context, scenario) -> list[Row]:
    """A row per spacecraft of ``scenario``: its model's state, parts, mass
    [kg] and centre of mass [cm from B] as the model gives them, facets,
    whether the spacecraft's values match the model and whether it fits its
    launcher. ``context`` has ``base_dir`` (the scenario file's folder, for
    mesh files) and ``cache`` (a ``model3d.MeshCache``). Nothing new is
    computed: ``model3d.derive``, ``model3d.stale_fields`` and
    ``analyses.launcher.launcher_check``, as the Problems panel's checks and
    the Design checks page."""
    from ..analyses.common import AnalysisError
    from ..analyses.launcher import launcher_check
    from ..model3d import model as model3d

    rows: list[Row] = []
    if scenario is None:
        return rows
    orbit_only = getattr(scenario, "simulation_mode", "") == "orbit_only"
    for sc in scenario.spacecraft:
        if sc.model is None:
            rows.append(state_row(sc.name, NO_MODEL, len(_HEADERS), "The spacecraft has no 3D model. Open 3D model "
                                                                    "builds one."))
            continue
        derived = model3d.derive(sc.model, context.base_dir, cache=context.cache)
        props = derived.mass_properties
        mass = f"{props.mass_kg:.4g}" if props is not None else "None"
        offset = (f"{100.0 * math.sqrt(sum(float(v) ** 2 for v in props.center_of_mass_m)):.1f}"
                  if props is not None else "None")
        facets = str(len(derived.facets)) if derived.facets is not None else "None"
        applies = sc.model.apply_mass_properties or (sc.model.apply_facets and not orbit_only)
        values, values_mark = values_text(model3d.stale_fields(sc, derived, orbit_only=orbit_only), applies)
        try:
            launcher, launcher_mark = launcher_text(launcher_check(sc, context.base_dir))
        except AnalysisError as exc:
            launcher, launcher_mark = "Cannot check", ""
            launcher_tip = str(exc)
        else:
            launcher_tip = ""
        state = MODEL_PROBLEMS if derived.errors else MODELLED
        tooltips = {}
        if derived.errors:
            tooltips[1] = "; ".join(derived.errors)
        if launcher_tip:
            tooltips[_LAUNCHER_COLUMN] = launcher_tip
        if values_mark == "bad":
            tooltips[_VALUES_COLUMN] = ("The spacecraft's values are not the ones its model gives. Open the 3D model "
                                        "and apply it again, or turn off applying it on its Use tab.")
        marks = {column: _MARKS[mark] for column, mark in ((_VALUES_COLUMN, values_mark),
                                                           (_LAUNCHER_COLUMN, launcher_mark)) if mark}
        muted = frozenset(column for column, mark, text in ((_VALUES_COLUMN, values_mark, values),
                                                            (_LAUNCHER_COLUMN, launcher_mark, launcher))
                          if not mark)
        rows.append(Row([sc.name, state, str(len(sc.model.parts)), mass, offset, facets, values, launcher],
                        tooltips=tooltips, muted=muted | (frozenset({1}) if derived.errors else frozenset()),
                        marks=marks))
    return rows


class ModelOverviewPage(OverviewPage):
    """Each spacecraft's 3D model at a glance (the kit's Overview page),
    with **Open 3D model** (:attr:`open_requested`)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        # The rows' context: a plain object, not the page, so the page holds no cycle through its rows callable.
        self._context = SimpleNamespace(base_dir=None, cache=None)
        super().__init__("The 3D model of each spacecraft: its parts, the mass and centre of mass it gives, its "
                         "facets, whether the spacecraft's values match it, and whether the stowed spacecraft fits "
                         "its launcher. Pick one, then open its 3D model.",
                         "Open 3D model", _HEADERS, rows=functools.partial(model_rows, self._context),
                         numeric=_NUMERIC, empty_text=_NO_SPACECRAFT_TEXT,
                         open_tip=lambda name: f"Open the 3D model of {name} on the Parts page.", parent=parent)
        self.table.view.setAccessibleName("Spacecraft models")

    def set_scenario(self, scenario, base_dir=None, problems: bool = False) -> None:
        """As :meth:`OverviewPage.set_scenario`; ``base_dir``: the folder of
        the scenario's file (mesh files are found from it); ``problems``: the
        scenario does not validate, and the table says so."""
        if self._context.cache is None and scenario is not None:
            from ..model3d import model as model3d

            self._context.cache = model3d.MeshCache()  # mesh files read once while the area is used
        self._context.base_dir = base_dir
        self.table.set_empty_text(_PROBLEMS_TEXT if problems else _NO_SPACECRAFT_TEXT)
        super().set_scenario(scenario)


# -- the Budgets pages, moved here (slice M-1) ---------------------------------------------------------------------


def _named(scenario, name: str):
    if scenario is None:
        return None
    return next((sc for sc in scenario.spacecraft if sc.name == name), None)


class SpacecraftBudgetPage(QWidget):
    """A Budgets page (``page``) of the picked spacecraft, under a
    spacecraft picker, filled from the scenario while it is shown (moved
    from the Budgets area, slice M-1). ``what`` names the page's table in
    the toasts ("equipment list"). :attr:`budgets_edited` carries
    (spacecraft name, section) after an edit, as the Budgets area's."""

    budgets_edited = Signal(str, object)
    calculation_requested = Signal(object)  # the page's "How was this computed?" (TR-R1b-04)

    def __init__(self, page: QWidget, what: str, tip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.page = page
        self.what = what
        self._scenario = None
        self._draft = None
        self._stale = False  # a scenario came while the page was not shown: shown, it fills
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(SPACE["sm"])
        self.picker = SpacecraftPicker(tip)
        self.picker.combo.setAccessibleName("Spacecraft")
        layout.addWidget(self.picker)
        layout.addWidget(page, 1)
        # Copy as CSV: the page's own (the window's Ctrl+Shift+C copies it too while it is shown).
        self.copy_action = QAction(icon("file-output", "text.secondary"), "Copy as CSV", self)
        self.copy_action.setToolTip(f"Copy the {what} as CSV, with the scenario's provenance")
        self.copy_action.triggered.connect(self.copy_csv)
        page.set_copy_action(self.copy_action)
        if hasattr(page, "calculation_requested"):
            page.calculation_requested.connect(self.calculation_requested)
        self.picker.picked_changed.connect(self._on_picked)

    # -- the scenario ---------------------------------------------------------------------------------------------
    def set_scenario(self, scenario, draft=None) -> None:
        """``scenario``: the edited scenario when it validates, else None;
        ``draft``: the scenario as edited, valid or not."""
        self._scenario = scenario
        self._draft = draft if draft is not None else scenario
        names = [sc.name for sc in self._draft.spacecraft] if self._draft is not None else []
        self.picker.update_names(names)
        self.refresh()

    def spacecraft_name(self) -> str:
        return self.picker.picked()

    def show_spacecraft(self, name: str) -> None:
        self.picker.pick(name)

    def _on_picked(self, _name: str) -> None:
        self.refresh()

    def shown(self) -> bool:
        """The page is the one shown."""
        return self.isVisibleTo(self.window())

    def refresh(self) -> None:
        """The page from the scenario; nothing while it is not shown."""
        if not self.shown():
            self._stale = True
            return
        self._stale = False
        name = self.spacecraft_name()
        names = [sc.name for sc in self._draft.spacecraft] if self._draft is not None else []
        scope(self, f"spacecraft[{names.index(name)}].budgets" if name in names else "")
        draft_sc = _named(self._draft, name)
        invalid = self._scenario is None and self._draft is not None and draft_sc is not None
        self.fill(draft_sc, _named(self._scenario, name), invalid)

    def fill(self, draft_sc, valid_sc, invalid: bool) -> None:
        """Give the page its spacecraft (each page's own arguments)."""
        raise NotImplementedError

    def refresh_if_stale(self, *_args) -> None:
        if self._stale:
            self.refresh()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh_if_stale()

    # -- edits and copy -------------------------------------------------------------------------------------------
    def _on_edited(self, section) -> None:
        self.budgets_edited.emit(self.spacecraft_name(), section)

    def copy_csv(self) -> str:
        """The page's table as CSV, to the clipboard, said in a toast.
        Returns the text copied ("" for none)."""
        text = self.page.csv_text()
        if not text:
            show_toast(self.window(), "Nothing to copy on this page yet.", kind="info")
            return ""
        QGuiApplication.clipboard().setText(text)
        show_toast(self.window(), f"Copied the {self.what} as CSV.")
        return text


class EquipmentListPage(SpacecraftBudgetPage):
    """Spacecraft model › Equipment list: the picked spacecraft's equipment
    list, power modes, system modes and power settings
    (:class:`.budgets_area.EquipmentPage`, moved from Budgets › Equipment).
    It edits the scenario as edited, valid or not."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(EquipmentPage(), "equipment list", "The spacecraft whose equipment list the page shows",
                         parent)
        self.page.edited.connect(self._on_edited)
        self.page.section_added.connect(self.add_section)
        # Each table's place in the spacecraft's budgets (gui.field_paths, TR-R1a-19b); this page is the scope
        # spacecraft[i].budgets of the spacecraft it shows (refresh). The power settings mix the section's own
        # fields: they are the section itself.
        tag_fields(self.page, {"items_table": "equipment", "modes_table": "equipment",
                               "system_modes_table": "modes", "settings_table": ""})
        tag(self.page.empty_state.button, "")  # Add Budgets Section
        for table in self.page.findChildren(EditableTable):  # a table's empty state adds to its table
            if own_tag(table) is not None:
                tag(table.empty.button, own_tag(table))

    def fill(self, draft_sc, valid_sc, invalid: bool) -> None:
        self.page.set_spacecraft(draft_sc, self._scenario)

    def add_section(self) -> None:
        """Add budgets section: a new section on the spacecraft shown."""
        name = self.spacecraft_name()
        if not name or self.page.section is not None:
            return
        self.budgets_edited.emit(name, new_section())
        show_toast(self.window(), f"Added a budgets section to {name}.")


class MassBudgetPage(SpacecraftBudgetPage):
    """Spacecraft model › Mass budget: the picked spacecraft's mass budget
    with maturity margins (:class:`.budgets_area.MassPage`, moved from
    Budgets › Mass)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(MassPage(), "mass budget", "The spacecraft whose mass budget the page shows", parent)

    def fill(self, draft_sc, valid_sc, invalid: bool) -> None:
        self.page.set_spacecraft(valid_sc, self._scenario, invalid)


class ModelWorkspace(Workspace):
    """The Spacecraft model area's pages (see the module's docstring)."""

    budgets_edited = Signal(str, object)  # (spacecraft, section): the Equipment list page's edit
    calculation_requested = Signal(object)
    add_spacecraft_requested = Signal()  # Mass and drag's empty state

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(AREA_TITLE, parent)
        self._scenario = None
        self._base_dir = None
        self._problems = False
        self._stale = False
        # The pages first, then their nodes: the first node shows its page at once (PageTree.add_page).
        self.overview_page = ModelOverviewPage()
        self.editor_page = ModelEditorPage()
        self.equipment_list_page = EquipmentListPage()
        self.equipment_page = self.equipment_list_page.page
        self.mass_budget_page = MassBudgetPage()
        self.mass_page = self.mass_budget_page.page
        self.mass_drag_page = BorrowedSectionPage(MASS_DRAG_PAGE, tip="The spacecraft whose mass and drag the "
                                                                      "page shows")
        from .model_analyses_widget import ModelAnalysesWidget

        self.results_view = ModelAnalysesWidget(tables=RESULT_TABLES, sizing=False, lazy=True)
        self.results_page = QScrollArea()  # its node comes after Design checks (add_checks_page)
        self.results_page.setWidgetResizable(True)
        self.results_page.setWidget(self.results_view)
        self.borrower = SectionBorrower(self, AREA_ID)
        self.overview_item = self.add_page(OVERVIEW_PAGE, self.overview_page)
        self.parts_item = self.add_tabs_page(PARTS_PAGE, self.editor_page, None, keys=[])
        self.tab_items = {title: self.add_tab_node(title, self.editor_page, title) for title in TAB_TITLES}
        self.mass_drag_item = self.add_page(MASS_DRAG_PAGE, self.borrower.add(self.mass_drag_page))
        self.equipment_item = self.add_page(EQUIPMENT_PAGE, self.equipment_list_page)
        self.mass_item = self.add_page(MASS_PAGE, self.mass_budget_page)
        self.checks_page = None  # the Design checks page, given by the window (add_checks_page)
        self.checks_item = None
        self.results_item = None
        self.mass_drag_page.spacecraft_picked.connect(self.pick)
        self.mass_drag_page.empty_state.button.clicked.connect(self.add_spacecraft_requested)
        self.overview_page.open_requested.connect(self.open_model)
        for page in (self.equipment_list_page, self.mass_budget_page):
            page.budgets_edited.connect(self.budgets_edited)
            page.calculation_requested.connect(self.calculation_requested)
            page.picker.picked_changed.connect(self.pick)
        self.editor_page.spacecraft_combo.currentTextChanged.connect(self.pick)
        self.editor_page.editor_changed.connect(self._on_editor_changed)
        self.tree.currentItemChanged.connect(lambda *_args: self._lay_out())

    def add_checks_page(self, widget: QWidget) -> None:
        """The Design checks page (``widget``: the Run area's page, moved
        here; a scroll area round ``DesignChecksWidget``), after the mass
        budget, and Results after it."""
        self.checks_page = widget
        self.checks_item = self.add_page(CHECKS_PAGE, widget)
        if self.results_item is None:  # Results stays last (M-4)
            self.results_item = self.add_page(RESULTS_PAGE, self.results_page)

    def set_spacecraft_list(self, spacecraft_list) -> None:
        self.editor_page.set_spacecraft_list(spacecraft_list)

    def set_scenario(self, scenario, draft=None, base_dir=None, problems: bool = False) -> None:
        """The scenario in the editor: ``scenario`` when it validates, else
        None; ``draft`` as edited, valid or not; ``base_dir`` the folder of
        its file; ``problems``: an open scenario that does not validate. Each
        page fills while it shows."""
        self._scenario, self._base_dir, self._problems = scenario, base_dir, problems
        for page in (self.equipment_list_page, self.mass_budget_page):
            page.set_scenario(scenario, draft)
        named = draft if draft is not None else scenario
        self.mass_drag_page.set_names([sc.name for sc in named.spacecraft] if named is not None else [])
        if self.overview_page.isVisibleTo(self.window()):
            self._fill_overview()
        else:
            self._stale = True

    def _fill_overview(self) -> None:
        self._stale = False
        self.overview_page.set_scenario(self._scenario, self._base_dir, self._problems)

    def refresh_if_stale(self, *_args) -> None:
        """The page shown filled from the scenario, when a scenario came
        while it was not shown (the window calls it when the area shows;
        the window itself may be hidden, as in a test, so no show event
        comes)."""
        if self._stale and self.overview_page.isVisibleTo(self.window()):
            self._fill_overview()
        for page in (self.equipment_list_page, self.mass_budget_page):
            page.refresh_if_stale()

    def showEvent(self, event) -> None:  # noqa: N802 -- Qt API name
        super().showEvent(event)
        self.refresh_if_stale()

    def _on_page_shown(self, page: QWidget) -> None:
        super()._on_page_shown(page)
        self.refresh_if_stale()

    # -- the spacecraft picked -------------------------------------------------------------------------------------

    def pick(self, name: str) -> None:
        """Spacecraft ``name`` on every page that has a picker (the one
        picked on a page is picked on the others)."""
        if not name:
            return
        for page in (self.equipment_list_page, self.mass_budget_page):
            if page.spacecraft_name() != name:
                page.show_spacecraft(name)
        if self.editor_page.picked() != name:
            if name not in self.editor_page.names():
                self.editor_page.refresh()  # its list follows the spacecraft list's signals, or its own show
            self.editor_page.pick(name)
        if self.overview_page.picked() != name:
            self.overview_page.pick(name)
        if self.mass_drag_page.picked() != name and name in self.mass_drag_page.names():
            self.mass_drag_page.pick(name)

    def open_model(self, name: str) -> None:
        """Overview's Open 3D model: spacecraft ``name``'s model on Parts."""
        self.pick(name)
        self.show_parts()

    def show_equipment(self, name: str = "") -> None:
        """Equipment list, of spacecraft ``name`` when given."""
        self.pick(name)
        self.tree.setCurrentItem(self.equipment_item)

    def show_mass_budget(self, name: str = "") -> None:
        self.pick(name)
        self.tree.setCurrentItem(self.mass_item)

    def show_mass_and_drag(self, name: str = "") -> None:
        """Mass and drag, of spacecraft ``name`` when given."""
        self.borrower.show(self.mass_drag_page, name)

    # -- the 3D model editor's pages (slice M-2) --------------------------------------------------------------------

    def editor(self):
        """The editor the pages show now, or None."""
        return self.editor_page.editor()

    def show_overview(self) -> None:
        self.tree.setCurrentItem(self.overview_item)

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
