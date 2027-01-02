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

"""ScenarioEditorWidget: the full scenario form, composing every
sub-editor into one :class:`schema.scenario.Scenario`. This is the single
place that assembles/disassembles a ``Scenario`` from widget state --
``MainWindow`` never touches individual fields itself.

Only edits what ``engine.service.SimulationService`` actually consumes
PLUS ground stations (pure scenario data, see
``ground_station_editor.py``'s docstring for why that's different from
sensors/actuators/FSW modes, which this editor deliberately omits).
"""

from __future__ import annotations

import copy
import re
from types import SimpleNamespace
from datetime import UTC, datetime

import shiboken6
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..engine import satellite_gallery
from ..engine.findings import explanation_lines
from ..engine.value_consequences import consequences
from ..engine.scenario_checks import plausibility_warnings
from ..engine.series_names import expected_series_names
from ..schema import power_modes
from ..schema.epochs import parse_epoch_utc
from ..schema.scenario import (
    GravityConfig,
    Scenario,
    ScenarioValidationError,
    SimSettings,
    SpaceWeatherConfig,
    ValueMark,
    live_value_marks,
    preset_status,
    problem_text,
    put_value_marks,
    rename_in_value_marks,
    resolve_value_path,
    value_mark_status,
)
from .feedback import bring_into_view, clear_field_error, show_field_error, show_toast
from .field_paths import scope, tag
from .json_view import ScenarioJsonView
from . import mission_guide
from .mission_guide import MissionGuide
from .assumptions_page import AssumptionsPage
from .payload_editor import PayloadsGroup
from .page_tree import PageTree, embed_dialog, watch_edits
from .ground_station_editor import GroundStationListWidget
from .link_editor import LinkListWidget
from .contact_editor import ContactListWidget
from .contact_result import ContactResultSection
from .cfs_editor import CfsEditor
from .ground_link_editor import GroundLinkEditor
from .docking_editor import DockingListWidget
from .mission_sequence_editor import MissionSequenceEditorWidget
from .monte_carlo_editor import MonteCarloGroupWidget, dispersion_nominals
from .solve_editor import SolveGroupWidget
from .sweep_editor import SweepGroupWidget
from .flow_layout import CappedColumn
from .operations_editor import OperationsEditor, default_section
from .problem_location import (GROUND_STATION, JSON_VIEW, MISSION_SEQUENCE, OPERATIONS, PROPAGATION, SCENARIO,
                               SPACECRAFT, locate, locate_field)
from .spacecraft_editor import (THERMAL_TAB, SpacecraftEditorDialog, SpacecraftLabels, SpacecraftListWidget,
                                tab_titles)
from .shell import INSET_INSIDE, inset_page, inset_stack
from .theme import CONTENT_MAX_WIDTH_PX, set_role
from .widgets import ComboBox, connect_while_alive, finish_form, out_of_range_boxes, typed_problem_boxes
from .workspace_panels import field_label



def _page(widget: QWidget, top: bool = False) -> QScrollArea:
    """``widget`` as a page of the tree: in a scroll area, so a long form
    never sets the window's height, and no wider than
    :data:`CONTENT_MAX_WIDTH_PX`. ``top``: at its own height at the top of
    the page; a form's rows were spread over a tall window, and a short
    one's lines floated in the middle of the page (UI audit UI-04). The
    area insets it (``shell.inset_page``)."""
    widget.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
    holder = QWidget()
    layout = CappedColumn(CONTENT_MAX_WIDTH_PX, holder)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(widget)
    if top:
        layout.addStretch(1)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QScrollArea.Shape.NoFrame)
    scroll.setWidget(holder)
    return scroll


def _cap_form(form: QWidget) -> None:
    """``form``, an embedded editor, no wider than
    :data:`CONTENT_MAX_WIDTH_PX` (UI audit UI-56). A form that scrolls
    itself keeps its scroll areas as wide as the page, so their scroll
    bars sit at the page's edge, beside the Inspector, with no strip that
    belongs to nothing between them; the content inside is capped and keeps
    the left edge, as on the Run page. A form that does not scroll is
    capped whole."""
    def outermost(area: QScrollArea) -> bool:
        parent = area.parentWidget()
        while parent is not None and parent is not form:
            if isinstance(parent, QScrollArea):
                return False
            parent = parent.parentWidget()
        return parent is form

    scrolls = [area for area in form.findChildren(QScrollArea) if outermost(area) and area.widget() is not None]
    if not scrolls:
        form.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
    for area in scrolls:
        area.widget().setMaximumWidth(CONTENT_MAX_WIDTH_PX)


def _validate(scenario: Scenario) -> None:
    """``scenario.validate()``; a wrong-typed value it trips over (one typed
    on the JSON page) is a validation error too, as ``load_scenario`` makes
    it, never a traceback."""
    try:
        scenario.validate()
    except ScenarioValidationError:
        raise
    except (TypeError, KeyError, ValueError, AttributeError, OverflowError) as exc:
        raise ScenarioValidationError(f"malformed value ({exc})") from exc


def _shared_by_forms(spacecraft, stations, *settings) -> tuple:
    """What a live form reads besides its own config: the names of the
    spacecraft and the ground stations, the simulation mode and the
    environment's settings."""
    return [config.name for config in spacecraft], [config.name for config in stations], *settings


class _Debounce(QObject):
    """Tells the editor a live form settled: 300 ms after its last edit,
    so a form is not validated at every keystroke."""

    settled = Signal()

    def __init__(self, form: QWidget, kind: str, node=None) -> None:
        super().__init__(form)
        self.form, self.kind, self.node = form, kind, node
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(300)  # [ms]
        self._timer.timeout.connect(self.settled)
        watch_edits(form, self.poke)

    def poke(self, *_args) -> None:
        self._timer.start()

    def waiting(self) -> bool:
        """Whether an edit waits to be applied."""
        return self._timer.isActive()

    def flush(self) -> None:
        """Apply now, if an edit is waiting."""
        if self._timer.isActive():
            self._timer.stop()
            self.flushing = True
            try:
                self.settled.emit()
            finally:
                self.flushing = False

    flushing = False  # settled because of flush() (a save, a run), not a pause in typing


class _FormNode:
    """A spacecraft's or ground station's node: its page, the config it
    shows, and its live form once the page was first shown."""

    def __init__(self, item, holder: QWidget, config) -> None:
        self.item, self.holder, self.config = item, holder, config
        self.form = None
        self.debounce = None


class ScenarioEditorWidget(QWidget):
    """Emits :attr:`changed` on any edit anywhere in the form (including
    inside the spacecraft/ground-station dialogs), so :class:`MainWindow`
    can track an unsaved-changes flag and re-run live validation.
    """

    changed = Signal()
    # The user paused in the name, the epoch or the description: what waits while they type follows.
    typing_settled = Signal()
    # (severity, text, shown text) after every revalidate(): the Problems dock lists them.
    problems_changed = Signal(list)
    # A page the Scenario page's guide points to that MainWindow owns
    # (mission_guide.TEMPLATES or mission_guide.ANALYSES).
    navigate_requested = Signal(str)
    # Form or JSON (the Form · JSON toggle, M4b): True in JSON mode.
    mode_changed = Signal(bool)
    # The scenario has an operations section (Scenario › Operations) or not.
    operations_presence_changed = Signal(bool)
    # A reference-data download a page asks for (engine.reference_data.DOWNLOADS key, decision EPH-3).
    download_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        # The scenario as a tree of pages (docs/ux-audit.md U-01): one page
        # per node, the spacecraft and ground stations each a node of their
        # own whose form applies edits as they are made (U-11). MainWindow
        # adds Templates and the Analyses to the same tree. JSON mode shows
        # the scenario's text in place of the tree (the Form · JSON toggle,
        # M4b; MainWindow puts the toggle in the Scenario area's header).
        self.page_tree = PageTree()
        self.mode_stack = QStackedWidget()
        self.mode_stack.addWidget(self.page_tree)
        outer_layout.addWidget(self.mode_stack, 1)
        self.problems: list = []
        self._form_errors: dict = {}  # a live form's problem, by form; the scenario is not valid while there is one
        self._applying = False  # a live form is writing its value: the lists need no rebuild
        self.typing = False  # changed is about a letter just typed: what is slow waits for typing_settled
        self._typing_timer = QTimer(self)
        self._typing_timer.setSingleShot(True)
        self._typing_timer.timeout.connect(self._settle_typing)
        self._restoring = False  # from_scenario() is bringing an undone or redone state back: keep_forms
        self._loading = False  # from_scenario() is filling the form: it validates once, at the end
        self.opening = False  # from_scenario() is validating what it filled: the problems are not an edit's
        self._spacecraft_nodes: list = []
        self._station_nodes: list = []
        self._environment_form = None
        self._label_forms: dict = {}  # area -> its titles (problem_display): SpacecraftLabels, a station form

        self.scenario_page = _page(self._build_identity_group(), top=True)
        for path, (name, _title) in self._FIELDS.items():  # each widget's field (gui.field_paths, TR-R1a-19)
            if isinstance(getattr(self, name, None), QWidget):
                tag(getattr(self, name), path)
        self.environment_page = self._build_propagation_group()
        self.spacecraft_page = _page(self._build_spacecraft_group())
        self.ground_station_page = _page(self._build_ground_station_group())
        self.links_page = _page(self._build_links_group(), top=True)
        self.docking_page = _page(self._build_docking_group(), top=True)  # schema 41 (decision MB-13)
        self.contact_page = _page(self._build_contact_group(), top=True)  # schema 42 (decision MB-19)
        self.payloads_page = _page(self._build_payloads_group(), top=True)  # schema 45 (decision PAY-1)
        self.ground_link_editor = GroundLinkEditor()  # schema 46 (docs/ground-link/GROUND_LINK_PLAN.md)
        self.ground_link_editor.section_changed.connect(self.set_ground_link)
        self.ground_link_page = _page(self.ground_link_editor, top=True)
        self.cfs_editor = CfsEditor()  # schema 47 (docs/cfs/CFS_PLAN.md)
        self.cfs_editor.section_changed.connect(self.set_cfs)
        self.cfs_page = _page(self.cfs_editor, top=True)
        # Its tree and form scroll themselves: in a plain page, which the area insets.
        self.mission_sequence_page = QWidget()
        QVBoxLayout(self.mission_sequence_page).addWidget(self._build_mission_sequence_group())
        self.monte_carlo_page = _page(self._build_monte_carlo_group(), top=True)
        self.sweep_page = _page(self._build_sweep_group(), top=True)  # schema 29 (UXR-S4)
        self.solve_page = _page(self._build_solve_group(), top=True)  # schema 31 (UXR-S6)
        # The project configuration (transparency plan, Phase 3d): its own
        # table scrolls, so the page is not put in a scroll area.
        self.assumptions_page = AssumptionsPage()
        self.assumptions_page.config_file_changed.connect(self._on_config_file_changed)
        self.assumptions_page.configuration_edited.connect(self.changed)
        # The scenario as JSON, edited directly (U-16).
        self.json_view = ScenarioJsonView()
        self.json_page = self.json_view
        self._applying_json = False
        self._json_stale = True
        self.json_view.applied.connect(self._apply_json)
        self.json_view.failed.connect(self._on_json_failed)
        self.json_view.discarded.connect(self._on_json_discarded)
        self.mode_stack.addWidget(self.json_page)
        self.mode_toggle = self._build_mode_toggle()
        tree = self.page_tree
        # "General", not "Scenario": the area and the breadcrumb already say Scenario (UI audit UI-52).
        self.scenario_item = tree.add_page("General", self.scenario_page)
        self.environment_item = tree.add_page("Environment", self.environment_page)
        self.spacecraft_item = tree.add_page("Spacecraft", self.spacecraft_page)
        self.ground_station_item = tree.add_page("Ground stations", self.ground_station_page)
        self.links_item = tree.add_page("Links", self.links_page)
        self.docking_item = tree.add_page("Docking", self.docking_page)
        self.contact_item = tree.add_page("Contact", self.contact_page)
        self.payloads_item = tree.add_page("Payloads", self.payloads_page)
        self.ground_link_item = tree.add_page("Ground link", self.ground_link_page)
        self.cfs_item = tree.add_page("NASA cFS", self.cfs_page)
        self.mission_sequence_item = tree.add_page("Mission sequence", self.mission_sequence_page)
        self.monte_carlo_item = tree.add_page("Monte Carlo", self.monte_carlo_page)
        self.sweep_item = tree.add_page("Sweep", self.sweep_page)
        self.solve_item = tree.add_page("Solve", self.solve_page)
        self.assumptions_item = tree.add_page("Assumptions", self.assumptions_page)
        # Scenario › Operations (decision FA-18): its node while the scenario has the section.
        self.operations_editor = OperationsEditor(
            tree, lambda: (self.spacecraft_list.to_list(), [gs.name for gs in self.ground_station_list.to_list()]),
            lambda: self.monte_carlo_item, self)
        self.operations_editor.edited.connect(self._on_operations_edited)
        self.operations_editor.form_error_changed.connect(self._on_operations_form_error)
        self.operations_editor.remove_requested.connect(self.remove_operations_section)
        self.operations_editor.presence_changed.connect(self.operations_presence_changed)
        tree.page_shown.connect(self._on_page_shown)
        tree.section_shown.connect(self._on_section_shown)
        self.spacecraft_list.set_edit_handler(self.show_spacecraft)
        self.ground_station_list.set_edit_handler(self.show_station)
        self.spacecraft_list.changed.connect(self._on_spacecraft_list_changed)
        self.ground_station_list.changed.connect(self._on_station_list_changed)
        self.spacecraft_list.reloaded.connect(self._on_spacecraft_list_changed)
        self.ground_station_list.reloaded.connect(self._on_station_list_changed)
        # The spacecraft forms show the tabs of the mode and offer the
        # stations there are: a new mode rebuilds the nodes (their sections
        # are the mode's tabs), a new station list the forms.
        self.simulation_mode_combo.currentIndexChanged.connect(self._on_spacecraft_list_changed_shape)

        # No footer under the tree (UI audit UI-09): the Problems panel lists
        # each error and plausibility warning (problems_changed), the top bar
        # and the status bar count them, and a field with an error is marked.

        self.changed.connect(self._sync_operations)  # before revalidate: a renamed station follows on its page
        self.changed.connect(self._refresh_link_choices)  # the ends of links and dockings follow the scenario
        self.changed.connect(self._revalidate_unless_typing)
        self.changed.connect(self._on_changed_for_json)
        self._rebuild_environment_form()
        self._rebuild_nodes(self._spacecraft_nodes, self.spacecraft_list.to_list(), self.spacecraft_item, "spacecraft")
        self._rebuild_nodes(self._station_nodes, self.ground_station_list.to_list(), self.ground_station_item,
                            "station")
        self.revalidate()

    # -- construction ------------------------------------------------------
    def _build_identity_group(self) -> QWidget:
        """The General page: the scenario's name, mode, epoch and
        description. No group title: the node is General and the area
        Scenario (UI audit UI-52)."""
        group = QWidget()
        form = QFormLayout(group)
        form.setContentsMargins(0, 0, 0, 0)
        self.name_edit = QLineEdit("new scenario")
        self.name_edit.textChanged.connect(self._on_text_edited)
        form.addRow("Name", self.name_edit)

        # First choice in the form, deliberately -- per the feature
        # request this responds to, simulation mode should be picked
        # "before starting with anything else". "Orbit only" is a
        # stricter, beginner-friendly mode: Scenario.validate() rejects
        # any spacecraft with fsw_mode/sensors/actuators/power set while
        # this is selected (see Scenario.simulation_mode's docstring) --
        # switching TO "Orbit only" on a scenario that already has those
        # set will make Save/Run fail with a specific error naming what to
        # remove, same "surface it, don't silently drop it" discipline as
        # everywhere else in this app.
        self.simulation_mode_combo = ComboBox()
        # Short enough for a choice field (UI-26), the detail in the tooltip: the
        # longer entries ended in "…, FSW, po…" (visual sweep VS-14).
        self.simulation_mode_combo.addItem("Full attitude (hardware, FSW, power)", userData="full_attitude")
        self.simulation_mode_combo.addItem("Orbit only (cannonball, no attitude)", userData="orbit_only")
        self.simulation_mode_combo.setToolTip(
            "Full attitude: sensors, actuators, FSW pointing/control, and power budgets are all available.\n"
            "Orbit only: a simpler cannonball spacecraft (drag_area_m2/srp_area_m2 as its average cross-section) "
            "for pure orbit-propagation questions (delta-V budgets, orbit lifetime, station-keeping cadence, ...) "
            "– no sensors/actuators/FSW/power on any spacecraft in this mode."
        )
        self.simulation_mode_combo.currentIndexChanged.connect(self.changed)
        form.addRow("Simulation mode", self.simulation_mode_combo)

        self.epoch_edit = QLineEdit("2030-01-01T00:00:00")
        self.epoch_edit.setPlaceholderText("ISO 8601 UTC, e.g. 2030-01-01T00:00:00")
        self.epoch_edit.setToolTip(
            "The real calendar date/time (UTC) the simulation starts at – 'sim time 0' in "
            "every plot. This matters beyond just a label: it fixes where the Sun and Moon "
            "actually are, so it affects eclipse timing, solar-panel power generation, Sun "
            "-pointing/Sun-safe attitude modes, and (for a Sun-synchronous orbit) which RAAN "
            "corresponds to a given local time of day. Must be ISO 8601 (as shown in the "
            "placeholder) – anything else fails validation."
        )
        self.epoch_edit.textChanged.connect(self._on_text_edited)
        form.addRow("Epoch (UTC)", self.epoch_edit)
        # An epoch typed with a UTC offset is converted to UTC when the field
        # is left, and this line says from what (audit 2026-12 HF-08, the
        # owner's decision: the field is labelled UTC, and a kept "+02:00"
        # was read as UTC on the plots).
        self.epoch_note = set_role(QLabel(""), role="small", tone="secondary")
        self.epoch_note.setWordWrap(True)
        self.epoch_note.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addRow(self.epoch_note)
        self._epoch_form = form
        form.setRowVisible(self.epoch_note, False)
        self._epoch_converted_to = ""  # the text the last conversion wrote
        self.epoch_edit.editingFinished.connect(self._convert_epoch_to_utc)
        self.epoch_edit.textChanged.connect(self._on_epoch_text_changed)

        # The guide to a first run and to everything else the tool does
        # (mission_guide), before the description: on a blank scenario the
        # description is empty, and the guide is what to read.
        self.mission_guide = MissionGuide()
        self.mission_guide.go_to.connect(self._on_guide_go_to)
        form.addRow(self.mission_guide)

        self.description_edit = QPlainTextEdit()
        self.description_edit.setTabChangesFocus(True)  # Tab leaves it, not typed in it: no keyboard trap (M9)
        # Was 60px (~2 lines) -- nowhere near enough for the built-in
        # template missions' own multi-paragraph descriptions (see
        # spacemissionstudio/scenarios/templates/), which needed constant
        # scrolling just to read a few lines at a time. Tall enough to
        # show most of one of those at once without letting this one
        # field dominate the whole scenario form (Propagation setup/
        # Spacecraft/Ground stations/Mission sequence/Monte Carlo all
        # need their own visible room below it) -- it still scrolls
        # internally for anything longer, same as before, just far less
        # eagerly.
        self.description_edit.setFixedHeight(220)
        self.description_edit.textChanged.connect(self._on_text_edited)
        form.addRow("Description", self.description_edit)
        finish_form(group)  # the choice at its width, one label column (UI audit UI-26)
        return group

    def _build_propagation_group(self) -> QWidget:
        """The Environment page: gravity and perturbations, the integrator
        and duration, and space weather, in :class:`PropagationSetupDialog`'s
        form, embedded and applied as it is edited (U-17; it used to be a
        read-only summary and a modal dialog). ``self._gravity`` /
        ``self._sim_settings`` / ``self._space_weather`` stay this widget's
        source of truth for those three dataclasses."""
        self._gravity = GravityConfig()
        self._fsw_exports: list = []  # FswExportRecord list, kept as loaded (see set_fsw_exports)
        self._firmware = None  # the firmware section (schema 23), kept as loaded (see set_firmware)
        self._operations = None  # schema.operations.OperationsConfig, kept as loaded (see set_operations)
        # The computed and overridden values (ValueMark list, Phase 5b): set by
        # a form's compute buttons and Give a reason..., kept with every edit.
        self._value_marks: list = []
        self._presets: list = []  # PresetRecord list: spacecraft made from a preset (Phase 5b)
        self._imports: list = []  # ImportRecord list: values read from a file (Phase 8c)
        self._overrides: list = []  # OverrideConfig list, kept as loaded (schema 32, decision OV-16)
        # The project configuration file the scenario names: the Assumptions
        # page sets it (and the JSON view); read again at each to_scenario().
        self._config_file: str | None = None
        # Which study the scenario is (audit HF-06): kept as loaded, set by the
        # main window (set_scenario_id) for a scenario that has none yet.
        self._scenario_id = ""
        self._sim_settings = SimSettings()
        self._space_weather = SpaceWeatherConfig()
        page = QWidget()
        page.setProperty(INSET_INSIDE, True)  # its form scrolls itself and insets its content inside
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        return page

    def inset_pages(self) -> None:
        """The Scenario area's pages at the page inset (UI audit UI-16): the
        tree's pages and the JSON page. The tree stays flush: it is the
        area's navigation."""
        inset_stack(self.page_tree.stack)
        inset_page(self.json_page)

    def _rebuild_environment_form(self) -> None:
        """A new Environment form from the current settings (after a load or
        an undo)."""
        from .propagation_setup_dialog import PropagationSetupDialog

        if self._environment_form is not None:
            self._form_errors.pop(id(self._environment_form), None)
            self._environment_form.setParent(None)
            self._environment_form.deleteLater()
        form = PropagationSetupDialog(self._gravity, self._sim_settings, self._space_weather,
                                      parent=self.environment_page, embedded=True)
        embed_dialog(form)
        _cap_form(form)  # its scroll bars at the page's edge (UI-56)
        self._environment_debounce = _Debounce(form, "environment")
        self._environment_debounce.settled.connect(self._on_form_settled)
        self.environment_page.layout().addWidget(form)
        self._environment_form = form
        form.space_weather_file.set_inputs(self._space_weather_inputs)  # the file the run reads (FA-12)
        # The integrator's tolerances from the project configuration, written into it (slice TR-R4-01); the
        # force model's Go to (TR-R4-03).
        form.set_configuration(self.assumptions_page)
        form.configuration_edited.connect(self._on_dynamics_configuration_edited)
        form.field_requested.connect(self._on_force_field_requested)
        form.download_requested.connect(self.download_requested)
        self._show_sequence_length()
        self._show_force_model(self._draft_scenario())

    def refresh_reference_data(self) -> None:
        """The reference data were read again: the Environment page's note on
        a missing ephemeris follows (decision EPH-3)."""
        if self._environment_form is not None:
            self._environment_form.refresh_ephemeris_note()

    def reread_configuration(self) -> None:
        """A page wrote the project configuration file (a model chosen in
        place, slice TR-R4-20): read it again, as after a tolerance."""
        self._on_dynamics_configuration_edited()

    def _on_dynamics_configuration_edited(self) -> None:
        """A tolerance on the Environment page went into the configuration
        file: the Assumptions page and the page read it again."""
        self.assumptions_page.refresh()
        if self._environment_form is not None:
            self._environment_form.set_configuration(self.assumptions_page)
        self.changed.emit()

    def _on_force_field_requested(self, path: str) -> None:
        """A force's Go to on the Environment page: the field that sets it."""
        spacecraft, stations = self._spacecraft_and_station_names()
        self.show_field(locate_field(path, spacecraft, stations))

    def _show_force_model(self, scenario) -> None:
        """The Environment page's force model and Not modelled list (slice
        TR-R4-03), as Explain gives them, for the scenario as edited."""
        form = self._environment_form
        if form is None:
            return
        from ..engine import scenario_explainer

        draft = copy.copy(scenario)
        # The values the configuration file sets, as the Assumptions page read them (no file read here).
        draft.configuration = SimpleNamespace(overrides=self.assumptions_page.overrides())
        try:
            terms = scenario_explainer.force_model(draft)
            not_modelled = scenario_explainer.not_modelled_lines(draft)
        except Exception:  # noqa: BLE001 -- a half-edited scenario: the page says it shows once it can be read
            terms, not_modelled = None, []
        form.set_force_model(terms, not_modelled)

    def _space_weather_inputs(self) -> tuple:
        """What the Environment page's space-weather file is found for: the
        form's space weather and duration as typed, the epoch, the project
        configuration file and whether a spacecraft has drag on."""
        form = self._environment_form
        base_dir = self._base_dir_provider() if self._base_dir_provider else None
        return (form.to_space_weather(), self.epoch_edit.text().strip(), form.to_sim_settings().duration_days,
                self._config_file, base_dir, any(sc.enable_drag for sc in self.spacecraft_list.to_list()))

    def refresh_space_weather_file(self, *_args) -> None:
        """The epoch, a spacecraft's drag or the configuration changed: the
        Environment page finds its space-weather file again (when shown)."""
        if self._environment_form is not None:
            self._environment_form.space_weather_file.refresh()

    def _show_sequence_length(self) -> None:
        """The note under Duration: how long the Mission Sequence runs (audit G4)."""
        if self._environment_form is None:
            return
        from ..engine.scenario_checks import sequence_length_text, sequence_span

        try:
            span = sequence_span(SimpleNamespace(mission_sequence=self.mission_sequence_editor.to_command_list(),
                                                 epoch_utc=self.epoch_edit.text().strip()))
        except Exception:  # noqa: BLE001 -- a step or the epoch not valid yet: Problems says why
            span = None
        self._environment_form.set_sequence_length(None if span is None else sequence_length_text(span))

    def _build_spacecraft_group(self) -> QGroupBox:
        group = QGroupBox("Spacecraft")
        layout = QVBoxLayout(group)
        self.spacecraft_list = SpacecraftListWidget()
        self.spacecraft_list.set_central_body_provider(lambda: self._gravity.central_body)
        self.spacecraft_list.set_gravity_degree_provider(lambda: self._gravity.central_body_degree)
        self.spacecraft_list.set_simulation_mode_provider(lambda: self.simulation_mode_combo.currentData())
        self.spacecraft_list.set_ground_station_names_provider(
            lambda: [gs.name for gs in self.ground_station_list.to_list()]
        )
        self.spacecraft_list.set_scenario_setup(self._scenario_setup, self._set_up_scenario, self._problem_with,
                                                self._satellite_to_save)
        self.spacecraft_list.set_epoch_provider(lambda: self.epoch_edit.text().strip())
        self.spacecraft_list.set_epoch_setter(self.epoch_edit.setText)
        self._base_dir_provider = None  # set_base_dir_provider
        self.spacecraft_list.value_marks_made.connect(self._on_value_marks_made)  # before its changed
        self.spacecraft_list.preset_used.connect(self._on_preset_used)
        self.spacecraft_list.import_recorded.connect(self._on_import_recorded)
        self.spacecraft_list.parts_renamed.connect(self._on_parts_renamed)
        self.spacecraft_list.set_imports_provider(lambda: self._imports)
        self.spacecraft_list.changed.connect(self.changed)
        self.spacecraft_list.changed.connect(self._refresh_monte_carlo_spacecraft_names)
        layout.addWidget(self.spacecraft_list)
        return group

    def _build_ground_station_group(self) -> QGroupBox:
        group = QGroupBox("Ground stations")
        layout = QVBoxLayout(group)
        self.ground_station_list = GroundStationListWidget()
        self.ground_station_list.changed.connect(self.changed)
        layout.addWidget(self.ground_station_list)
        return group

    def _build_links_group(self) -> QGroupBox:
        """Scenario › Links (schema 12, decision XL-1): crosslinks, downlinks and uplinks."""
        group = QGroupBox("Links")
        layout = QVBoxLayout(group)
        self.link_list = LinkListWidget()
        scope(self.link_list, "links")
        self.link_list.changed.connect(self.changed)
        layout.addWidget(self.link_list)
        return group

    def _build_docking_group(self) -> QGroupBox:
        """Scenario › Docking (schema 41, decision MB-13): spacecraft joined at their ports."""
        group = QGroupBox("Docking")
        layout = QVBoxLayout(group)
        self.docking_list = DockingListWidget()
        scope(self.docking_list, "dockings")
        self.docking_list.changed.connect(self.changed)
        layout.addWidget(self.docking_list)
        return group

    def _build_contact_group(self) -> QGroupBox:
        """Scenario › Contact (schema 42, decision MB-19): studies of bodies that touch, beside the run."""
        group = QGroupBox("Contact")
        layout = QVBoxLayout(group)
        self.contact_list = ContactListWidget()
        scope(self.contact_list, "contact_studies")
        self.contact_result = ContactResultSection()
        self.contact_result.hide()  # until a study is selected
        self.contact_list.selected.connect(self.contact_result.show_study)
        self.contact_list.changed.connect(self.changed)
        self.docking_list.renamed.connect(lambda old, new: self._rename_in_contact_studies("docking", old, new))
        layout.addWidget(self.contact_list)
        layout.addWidget(self.contact_result)
        layout.addStretch(1)
        return group

    def _build_payloads_group(self) -> PayloadsGroup:
        """Scenario › Payloads (schema 45, decision PAY-1): the instruments, beside the run."""
        self.payloads_group = PayloadsGroup()
        scope(self.payloads_group.list, "payloads.items")
        self.payloads_group.list.changed.connect(self.changed)
        self.payloads_group.pass_on.asked.connect(self.pass_payload_on)
        return self.payloads_group

    def _rename_in_contact_studies(self, key: str, old_name: str, new_name: str) -> None:
        """A contact study follows its renamed docking or spacecraft."""
        from ..schema import contact as contact_schema

        studies = self.contact_list.to_list()
        if contact_schema.rename(studies, key, old_name, new_name):
            self.contact_list.from_list(studies)

    def _on_parts_renamed(self, spacecraft: str, names: dict) -> None:
        """Parts renamed in a 3D model editor: the contact studies that name them follow."""
        from ..schema import contact as contact_schema

        studies = self.contact_list.to_list()
        if contact_schema.follow_part_names(studies, self.docking_list.to_list(), spacecraft, names):
            self.contact_list.from_list(studies)

    def _refresh_link_choices(self) -> None:
        """The Links page offers the scenario's spacecraft and stations as a
        link's ends, and its third bodies as the bodies that block it; the
        Docking, Contact and Payloads pages offer the spacecraft."""
        if not hasattr(self, "payloads_group"):
            return
        from ..schema.arms import all_segments

        configs = self.spacecraft_list.to_list()
        spacecraft = [sc.name for sc in configs]
        self.docking_list.set_spacecraft(spacecraft, {sc.name: [segment.name for segment in all_segments(sc)]
                                                      for sc in configs if all_segments(sc)})
        self.contact_list.set_choices([docking.name for docking in self.docking_list.to_list()], spacecraft)
        self.payloads_group.list.set_spacecraft(configs)
        self.link_list.set_terminals(spacecraft,
                                     [gs.name for gs in self.ground_station_list.to_list()])
        self.link_list.set_third_bodies([body for body in self._gravity.third_body_perturbers
                                         if body != self._gravity.central_body])

    def _build_mission_sequence_group(self) -> QGroupBox:
        group = QGroupBox("Mission sequence")
        layout = QVBoxLayout(group)
        self.mission_sequence_editor = MissionSequenceEditorWidget()
        self.mission_sequence_editor.set_spacecraft_names_provider(
            lambda: [sc.name for sc in self.spacecraft_list.to_list()]
        )
        self.mission_sequence_editor.set_ground_station_names_provider(
            lambda: [gs.name for gs in self.ground_station_list.to_list()]
        )
        self.mission_sequence_editor.set_series_names_provider(self._expected_series_names)
        self.mission_sequence_editor.set_power_modes_provider(self._run_power_modes)
        self.mission_sequence_editor.changed.connect(self.changed)
        self.mission_sequence_editor.changed.connect(self._show_sequence_length)
        self.epoch_edit.textChanged.connect(self._show_sequence_length)  # an epoch stop counts from it
        self.changed.connect(self.refresh_space_weather_file)  # the epoch, drag, the configuration (FA-12)
        self.mission_sequence_editor.form_shown.connect(self._on_step_form_shown)
        layout.addWidget(self.mission_sequence_editor)
        return group

    def _build_monte_carlo_group(self) -> MonteCarloGroupWidget:
        self.monte_carlo_group = MonteCarloGroupWidget()
        self.monte_carlo_group.changed.connect(self.changed)
        self.monte_carlo_group.set_series_names_provider(self._expected_series_names)
        self.monte_carlo_group.set_paths_source(self._dispersion_paths)
        self._refresh_monte_carlo_spacecraft_names()
        return self.monte_carlo_group

    def _dispersion_paths(self, dispersion) -> tuple[list, str]:
        """The Basilisk paths ``dispersion`` writes in each run, with what
        each accessor gives, or the reason the batch cannot draw it
        (TR-R6-20, decision MCP-1)."""
        from ..engine.monte_carlo import path_object, written_paths

        try:
            paths = written_paths(dispersion, self.draft_scenario())
        except Exception as exc:  # noqa: BLE001 -- shown as the reason; the run refuses it the same way
            return [], str(exc)
        return [(path, path_object(path, dispersion)) for path in paths], ""

    def _build_sweep_group(self) -> SweepGroupWidget:
        self.sweep_group = SweepGroupWidget()
        self.sweep_group.changed.connect(self.changed)
        self.sweep_group.outcomes_requested.connect(lambda: self.page_tree.tree.setCurrentItem(self.monte_carlo_item))
        return self.sweep_group

    def _build_solve_group(self) -> SolveGroupWidget:
        self.solve_group = SolveGroupWidget()
        self.solve_group.changed.connect(self.changed)
        return self.solve_group

    def _refresh_solve_targets(self) -> None:
        """What a solve variable and goal can name: the spacecraft and the
        labelled commands as they are now."""
        from ..schema.sweep import labelled_commands

        commands = labelled_commands(self.mission_sequence_editor.to_command_list())
        self.solve_group.set_targets([sc.name for sc in self.spacecraft_list.to_list()],
                                     [(label, command.kind) for label, command in commands.items()])

    def apply_solved_values(self, values: dict) -> int | None:
        """Write a solve's ``values`` (``{variable key: value}``) into the
        edited scenario as one edit, which Undo takes back (decision TG-5);
        the number written, or None when the scenario no longer has every
        variable the values name."""
        from ..engine import sweep_values
        from ..engine.sweep_values import SweepValueError

        self.flush_forms()
        scenario = self._draft_scenario()
        config = scenario.solve
        if config is None or any(variable.key() not in values for variable in config.variables):
            return None
        try:
            for variable in config.variables:
                sweep_values.write(scenario, variable.value, variable.target, float(values[variable.key()]), {})
        except SweepValueError:
            return None
        self.from_scenario(scenario)
        self.changed.emit()
        return len(config.variables)

    def pass_payload_on(self, name: str, spacecraft: str, parts: list, node: str) -> bool:
        """Give the values of the payload ``name`` to ``parts`` of ``spacecraft`` as one edit, which Undo takes back
        (decision PAY-7); False, with the reason shown, when that cannot be."""
        from ..payloads import pass_on
        from .feedback import report

        self.flush_forms()
        try:
            scenario = pass_on.pass_on(self._draft_scenario(), name, spacecraft, parts, node)
            scenario.validate()
        except (pass_on.PayloadError, ScenarioValidationError) as exc:
            report(self, f"Not passed on: {exc}", kind="error")
            return False
        self.from_scenario(scenario)
        self.changed.emit()
        report(self, f"{spacecraft} has the values of {name}", kind="success")
        return True

    def set_orbit(self, name: str, orbit) -> bool:
        """Make ``orbit`` (an ``OrbitIC``) the initial orbit of spacecraft
        ``name`` as one edit, which Undo takes back (decision OD-6); False
        without that spacecraft."""
        self.flush_forms()
        scenario = self._draft_scenario()
        config = next((sc for sc in scenario.spacecraft if sc.name == name), None)
        if config is None:
            return False
        config.orbit = orbit
        self.from_scenario(scenario)
        self.changed.emit()
        return True

    def _refresh_sweep_targets(self) -> None:
        """What a sweep variable can name: the spacecraft, the stations and
        the labelled commands as they are now."""
        from ..schema.sweep import labelled_commands

        commands = labelled_commands(self.mission_sequence_editor.to_command_list())
        self.sweep_group.set_targets([sc.name for sc in self.spacecraft_list.to_list()],
                                     [gs.name for gs in self.ground_station_list.to_list()],
                                     [(label, command.kind) for label, command in commands.items()])

    def _refresh_monte_carlo_spacecraft_names(self) -> None:
        spacecraft = self.spacecraft_list.to_list()
        self.monte_carlo_group.set_spacecraft_names(
            [sc.name for sc in spacecraft],
            {sc.name: dispersion_nominals(sc) for sc in spacecraft})

    # -- the tree's spacecraft and ground station nodes ---------------------
    def _rebuild_nodes(self, nodes: list, configs: list, parent_item, kind: str) -> None:
        """One node per spacecraft or station under ``parent_item``, each
        with an empty page its form fills when first shown. A spacecraft's
        node has a section per tab of its editor."""
        current = self.page_tree.current_page()
        shown = next((node.config.name for node in nodes if node.holder is current), None)
        current_item = self.page_tree.tree.currentItem()
        section = self.page_tree.section_key(current_item) if current_item is not None and shown else None
        for node in nodes:
            self._form_errors.pop(id(node), None)
            self.page_tree.remove(node.item)
        nodes.clear()
        tabs = tab_titles(self.simulation_mode_combo.currentData()) if kind == "spacecraft" else []
        for index, config in enumerate(configs):
            holder = QWidget()
            QVBoxLayout(holder).setContentsMargins(0, 0, 0, 0)
            # Its form's fields are of this item of the list (gui.field_paths, TR-R1a-19).
            scope(holder, f"{'spacecraft' if kind == 'spacecraft' else 'ground_stations'}[{index}]")
            holder.setProperty("formKind", kind)
            holder.setProperty(INSET_INSIDE, True)  # its form scrolls itself and insets its content inside
            node = _FormNode(self.page_tree.add_page(config.name, holder, parent_item), holder, config)
            for title in tabs:
                self.page_tree.add_section(title, title, node.item)
            node.item.setExpanded(False)  # its tabs show when it is opened
            nodes.append(node)
        again = next((node for node in nodes if node.config.name == shown), None)
        if again is not None:
            if section is None or not self.page_tree.show_section(again.item, section):
                self.page_tree.tree.setCurrentItem(again.item)
        elif shown is not None:
            self.page_tree.tree.setCurrentItem(parent_item)
        self._update_problem_counts()

    def _on_spacecraft_list_changed_shape(self) -> None:
        """A new simulation mode: the spacecraft nodes' sections change."""
        self._rebuild_nodes(self._spacecraft_nodes, self.spacecraft_list.to_list(), self.spacecraft_item,
                            "spacecraft")

    def _on_spacecraft_list_changed(self) -> None:
        self._follow_list(self._spacecraft_nodes, self.spacecraft_list.to_list(), self.spacecraft_item, "spacecraft")

    def _on_station_list_changed(self) -> None:
        self._follow_list(self._station_nodes, self.ground_station_list.to_list(), self.ground_station_item,
                          "station")
        if not self._restoring:  # then every form's shared part is the same (_shared_by_forms)
            self._reset_spacecraft_forms()  # their pointing target lists the stations

    def _follow_list(self, nodes: list, configs: list, parent_item, kind: str) -> None:
        """After a list changed outside its nodes' forms (Add, Remove, a
        generator, the 3D model editor, Undo): rebuild the nodes when the
        list's shape changed, else refresh the forms whose config changed."""
        if self._applying:
            return
        if [node.config.name for node in nodes] != [config.name for config in configs]:
            self._rebuild_nodes(nodes, configs, parent_item, kind)
            return
        for node, config in zip(nodes, configs):
            if node.config is not config:
                same = self._restoring and node.config == config and self._settled(node.form, node.debounce, id(node))
                node.config = config
                if not same:
                    self._drop_form(node)

    def _settled(self, form, debounce, key: int) -> bool:
        """Whether ``form`` shows its config and nothing else: no edit
        waits, no error is shown or held, and no field has a value out of
        its range. An undo keeps such a form when its config is the same
        (decision RESP-5); ``key`` is its entry in :attr:`_form_errors`."""
        held = getattr(self, "_held", None)
        return form is None or not (
            key in self._form_errors or debounce.waiting() or (held is not None and held[0] is form)
            or out_of_range_boxes(form) or typed_problem_boxes(form))

    def _drop_form(self, node: _FormNode) -> None:
        """Forget ``node``'s form; it is built again from its config, now if
        its page is shown."""
        self._form_errors.pop(id(node), None)
        for section in self.page_tree.sections(node.item):
            self.page_tree.set_section_widget(section, None)
        if node.form is not None:
            node.form.setParent(None)
            node.form.deleteLater()
            node.form = node.debounce = None
        if self.page_tree.current_page() is node.holder:
            self._build_form(node)

    def _reset_spacecraft_forms(self) -> None:
        for node in self._spacecraft_nodes:
            self._drop_form(node)

    def _on_page_shown(self, page) -> None:
        if page is self.sweep_page:
            self._refresh_sweep_targets()
        if page is self.solve_page:
            self._refresh_solve_targets()
        node = self._node_of(page)
        if node is not None and node.form is None:
            self._build_form(node)

    def _on_section_shown(self, page, key: str) -> None:
        node = self._node_of(page)
        if node is not None and node.form is not None and node in self._spacecraft_nodes:
            node.form.show_tab(key)

    def _on_spacecraft_tab_changed(self, tabs, _index: int) -> None:
        """The form moved to another tab itself (to a problem's field): the
        tree follows."""
        node = next((n for n in self._spacecraft_nodes if n.form is not None and n.form.tabs is tabs), None)
        if node is not None and self.page_tree.current_page() is node.holder:
            self.page_tree.show_section(node.item, tabs.tabText(tabs.currentIndex()))

    def _node_of(self, page):
        return next((node for node in self._spacecraft_nodes + self._station_nodes if node.holder is page), None)

    def _build_form(self, node: _FormNode) -> None:
        """``node``'s live form: the spacecraft or station editor, embedded."""
        if node in self._spacecraft_nodes:
            row = self._spacecraft_nodes.index(node)
            others = sorted(c.name for i, c in enumerate(self.spacecraft_list.to_list()) if i != row)
            spacecraft_list = self.spacecraft_list
            form = SpacecraftEditorDialog(
                config=node.config, parent=node.holder, other_spacecraft_names=others,
                simulation_mode=self.simulation_mode_combo.currentData(),
                ground_station_names=[gs.name for gs in self.ground_station_list.to_list()],
                epoch_provider=spacecraft_list._epoch_provider, epoch_setter=spacecraft_list._epoch_setter,
                base_dir_provider=spacecraft_list._base_dir_provider,
                central_body_provider=spacecraft_list._central_body_provider, embedded=True,
                imports_provider=lambda: self._imports)
            form.import_recorded.connect(self._on_import_recorded)
            form.model_editor_opener = lambda node=node: self._open_model_editor_of(node)
            form.set_fsw_step_provider(lambda: self._sim_settings.fsw_rate_s())
            kind = "spacecraft"
        else:
            from .ground_station_editor import GroundStationEditorDialog

            row = self._station_nodes.index(node)
            others = sorted(c.name for i, c in enumerate(self.ground_station_list.to_list()) if i != row)
            form = GroundStationEditorDialog(config=node.config, parent=node.holder, other_names=others,
                                             embedded=True)
            kind = "station"
        embed_dialog(form)
        _cap_form(form)  # its scroll bars at the page's edge (UI-56)
        if kind == "spacecraft":
            form.other_titles = self._environment_title
        node.holder.layout().addWidget(form)
        node.form = form
        if kind == "spacecraft":
            # The tree's sections are the tabs (U-01): no tab bar too.
            form.tabs.tabBar().hide()
            form.tabs.setDocumentMode(True)
            for section in self.page_tree.sections(node.item):
                self.page_tree.set_section_widget(section, form.tab_page(self.page_tree.section_key(section)))
            connect_while_alive(form.tabs.currentChanged, self._on_spacecraft_tab_changed, sender=form.tabs)  # K-44
        node.debounce = _Debounce(form, kind, node)
        node.debounce.settled.connect(self._on_form_settled)
        if kind == "spacecraft":
            form.model_edited.connect(node.debounce.poke)  # Remove the model: an edit no field shows
        if kind == "spacecraft":  # its sections are built in turn: watch each one's fields as it comes
            form.section_built.connect(self._on_section_built)
            form.value_computed.connect(lambda path, value, source, node=node:
                                        self._on_value_computed(node, path, value, source))
            form.reason_requested.connect(lambda path, node=node: self._on_reason_requested(node, path))
            form.attitude_mode_requested.connect(self._on_attitude_mode_requested)
            form.satellite_requested.connect(lambda node=node: self._on_satellite_requested(node))
            form.satellite_save_requested.connect(lambda node=node: self._on_satellite_save_requested(node))
            self._show_value_marks(self._draft_scenario())
        if out_of_range_boxes(form):  # a value from the file outside its box's range: say so now
            self.revalidate()

    def _on_section_built(self, page: QWidget) -> None:
        """A spacecraft form built another section: its edits settle the
        form like the others', and a value out of its box's range is said."""
        node = next((n for n in self._spacecraft_nodes if n.form is self.sender()), None)
        if node is None or node.debounce is None:
            return
        watch_edits(page, node.debounce.poke)
        if out_of_range_boxes(page):
            self.revalidate()
        elif node.form.all_sections_built():
            self._update_problem_counts()  # now the tab of each problem's field is known

    def _on_form_settled(self) -> None:
        debounce = self.sender()
        typing = not debounce.flushing
        if debounce.kind == "environment":
            self._apply_environment(debounce.form, typing=typing)
        elif debounce.node is not None and debounce.node.form is debounce.form:
            self._apply_node(debounce.node, debounce.kind, typing=typing)

    # -- an error while the user is still typing (audit 2026-12 VC-06) ---------------------
    # One transient edit (a name cleared before the new one is typed) set off six error signals: the
    # field's message, a banner that moved the field down, the Problems panel, red tree badges, the top
    # bar and the status bar. While the field with the error has the focus, only the field shows it; the
    # rest follows once the user pauses (SETTLE_MS) or leaves the field, or before a save or a run.
    SETTLE_MS = 1000  # [ms]

    def _typing_in(self, form) -> bool:
        """Whether the focus is in ``form``: the user is typing there."""
        focus = QApplication.focusWidget()
        return focus is not None and form is not None and form.isAncestorOf(focus)

    def _hold(self, form, apply) -> None:
        """Show ``form``'s error everywhere only when the user pauses or
        leaves it: ``apply`` then applies the form again, not typing."""
        self._held = (form, apply)
        if not hasattr(self, "_settle_timer"):
            self._settle_timer = QTimer(self)
            self._settle_timer.setSingleShot(True)
            self._settle_timer.timeout.connect(self.settle_held)
            connect_while_alive(QApplication.instance().focusChanged, self._on_app_focus_changed)
        self._settle_timer.start(self.SETTLE_MS)

    def _drop_held(self, form) -> None:
        """``form`` applied without an error, or with it shown: nothing waits."""
        held = getattr(self, "_held", None)
        if held is not None and held[0] is form:
            self._held = None
            self._settle_timer.stop()

    def settle_held(self) -> None:
        """Show the error held while the user typed: in the banner, the
        tree, the counts and the Problems list."""
        held = getattr(self, "_held", None)
        if held is None:
            return
        self._held = None
        self._settle_timer.stop()
        held[1]()

    def _on_app_focus_changed(self, _old, _new) -> None:
        held = getattr(self, "_held", None)
        if held is not None and not self._typing_in(held[0]):  # the user left the form
            self.settle_held()

    def _apply_environment(self, form, typing: bool = False) -> None:
        """The Environment form's values, when they validate. ``typing``:
        a pause in the user's typing, not a save or a run (VC-06)."""
        try:
            gravity, sim_settings, space_weather = form.to_gravity(), form.to_sim_settings(), form.to_space_weather()
            gravity.validate()
            sim_settings.validate()
            space_weather.validate()
        except (ScenarioValidationError, ValueError) as exc:
            location = locate(str(exc))
            path = location.path if location is not None and location.area == PROPAGATION else ""
            if typing and self._typing_in(form) and id(form) not in self._form_errors:
                form.show_problem(path, str(exc), focus=False, banner=False)  # the field only, for now
                self._hold(form, lambda: self._apply_environment(form))
                return
            self._drop_held(form)
            form.show_problem(path, str(exc), focus=False)
            self._form_errors[id(form)] = str(exc)
            self.revalidate()
            return
        self._drop_held(form)
        form.clear_problem()
        self._form_errors.pop(id(form), None)
        if (gravity, sim_settings, space_weather) == (self._gravity, self._sim_settings, self._space_weather):
            self.revalidate()
            return
        self._gravity, self._sim_settings, self._space_weather = gravity, sim_settings, space_weather
        self.changed.emit()

    def _rename_link_and_docking_ends(self, old_name: str, new_name: str) -> None:
        """The ends of the links (schema 12) and of the dockings (schema 41) follow a renamed spacecraft or station."""
        from ..schema import docking as docking_schema
        from ..schema import links as links_schema

        for widget, schema in ((self.link_list, links_schema), (self.docking_list, docking_schema)):
            renamed = widget.to_list()
            if schema.rename(renamed, old_name, new_name):
                widget.from_list(renamed)
        self._rename_in_contact_studies("spacecraft", old_name, new_name)
        self.payloads_group.list.rename_spacecraft(old_name, new_name)

    def _rename_in_other_pages(self, node: _FormNode, kind: str, new_name: str) -> None:
        """What else names a spacecraft or a station follows its new name, in
        the same edit: the other spacecraft (the chief of a formation, the
        station an antenna or an instrument points at, the attitude
        timeline), the Mission Sequence, the Monte Carlo batch, the export
        records and the firmware projects. ``schema.references`` finds them,
        as the JSON page's rename does (decision E2E-D7)."""
        from ..schema import references

        for other in self._spacecraft_nodes:  # an edit that waits in another form goes in first
            if other is not node and other.debounce is not None:
                other.debounce.flush()
        self.mission_sequence_editor.flush()
        batch = self.monte_carlo_group
        batch.flush()
        old_name = node.config.name
        before = [*self.spacecraft_list.to_list()]
        view = SimpleNamespace(
            spacecraft=copy.deepcopy(before), ground_stations=copy.deepcopy(self.ground_station_list.to_list()),
            mission_sequence=copy.deepcopy(self.mission_sequence_editor.to_command_list()),
            monte_carlo=batch.lists(), fsw_exports=copy.deepcopy(self._fsw_exports),
            firmware=copy.deepcopy(self._firmware), value_marks=[], presets=[], imports=[])
        names = [new_name if sc.name == old_name else sc.name for sc in before] if kind == "spacecraft" else None
        rename = references.rename_spacecraft if kind == "spacecraft" else references.rename_ground_station
        rename(view, old_name, new_name)
        self._fsw_exports, self._firmware = view.fsw_exports, view.firmware
        # One edit: the list of the renamed item tells of it (replace_config), so these stay quiet.
        quiet = [(widget, widget.blockSignals(True)) for widget in
                 (self.mission_sequence_editor, batch, self.spacecraft_list)]
        try:
            if view.mission_sequence != self.mission_sequence_editor.to_command_list():
                self.mission_sequence_editor.from_command_list(view.mission_sequence)
            if view.monte_carlo != batch.lists():
                batch.set_lists(view.monte_carlo)
            if names is not None:
                batch.set_spacecraft_names(names, {sc.name: dispersion_nominals(sc) for sc in view.spacecraft})
            for row, (other, config) in enumerate(zip(self._spacecraft_nodes, view.spacecraft)):
                if other is node:
                    continue
                if config != other.config:
                    other.config = config
                    self.spacecraft_list.replace_config(row, config)
                if id(other) not in self._form_errors:  # a value that is being corrected stays
                    self._drop_form(other)  # its choices name the spacecraft and the stations
        finally:
            for widget, blocked in quiet:
                widget.blockSignals(blocked)

    def _rename_docking_segment(self, old, new) -> None:
        """A port on an arm follows a new name of its segment (schema 44)."""
        from ..schema import docking as docking_schema

        dockings = self.docking_list.to_list()
        if docking_schema.rename_segment(dockings, new.name, old, new):
            self.docking_list.from_list(dockings)

    def _apply_node(self, node: _FormNode, kind: str, typing: bool = False) -> None:
        """A spacecraft's or station's form's values, when they validate:
        written into its list, and the node renamed when the name changed.
        ``typing``: a pause in the user's typing, not a save or a run (VC-06)."""
        nodes, config_list, area = ((self._spacecraft_nodes, self.spacecraft_list, SPACECRAFT) if kind == "spacecraft"
                                    else (self._station_nodes, self.ground_station_list, GROUND_STATION))
        if node not in nodes:  # its list was rebuilt while an edit waited: the node and its form are gone
            return
        form, row = node.form, nodes.index(node)
        name = form.name_edit.text().strip()
        others = {c.name for i, c in enumerate(config_list.to_list()) if i != row}
        what = "spacecraft" if kind == "spacecraft" else "ground station"
        error, config = "", None
        if not name:
            error = f"{node.config.name}: name must not be empty"
        elif name in others:
            error = f"{name}: name – a {what} named {name!r} already exists"
        else:
            try:
                config = form.to_dataclass()
            except (ScenarioValidationError, ValueError) as exc:
                error = str(exc)
        if error:
            location = locate(error, [name, node.config.name]) if kind == "spacecraft" else \
                locate(error, station_names=[name, node.config.name])
            path = location.path if location is not None and location.area == area else ""
            before_dash = re.split(" (?:–|--) ", error, maxsplit=1)[0]  # the form's en dash, or a message's "--"
            path = path or ("name" if "name" in before_dash else "")
            if typing and self._typing_in(form) and id(node) not in self._form_errors:
                form.show_problem(path, error, focus=False, banner=False)  # the field only, for now
                self._hold(form, lambda: self._apply_node(node, kind))
                return
            self._drop_held(form)
            form.show_problem(path, error, focus=False)
            self._form_errors[id(node)] = error
            self.revalidate()
            return
        self._drop_held(form)
        form.clear_problem()
        self._form_errors.pop(id(node), None)
        if config == node.config:
            self.revalidate()
            return
        if config.name != node.config.name:  # its computed and overridden values follow the name (Phase 5b)
            rename_in_value_marks(self._value_marks, "spacecraft" if kind == "spacecraft" else "ground_stations",
                                  node.config.name, config.name)
            for record in [*self._presets, *self._imports] if kind == "spacecraft" else ():  # (8c) imports too
                if record.spacecraft == node.config.name:
                    record.spacecraft = config.name
            from ..schema import operations as operations_schema  # the plan's targets, stations and locks follow

            operations_schema.rename(self._operations, "spacecraft" if kind == "spacecraft" else "ground_station",
                                     node.config.name, config.name)
            from ..schema import sweep as sweep_schema  # a sweep variable's target follows (schema 29)

            sweep = self.sweep_group.to_dataclass()
            if sweep is not None:
                sweep_schema.rename(sweep, "spacecraft" if kind == "spacecraft" else "ground_station",
                                    node.config.name, config.name)
                self.sweep_group.from_dataclass(sweep)
            from ..schema import solve as solve_schema  # a solve's variables and goals follow (schema 31)

            solve = self.solve_group.to_dataclass()
            if solve is not None:
                solve_schema.rename(solve, "spacecraft" if kind == "spacecraft" else "ground_station",
                                    node.config.name, config.name)
                self.solve_group.from_dataclass(solve)
            self._rename_link_and_docking_ends(node.config.name, config.name)
            from ..schema import overrides as overrides_schema  # an override's module follows (schema 32)

            overrides_schema.rename(self._overrides, "spacecraft" if kind == "spacecraft" else "ground_station",
                                    node.config.name, config.name, [sc.name for sc in self.spacecraft_list.to_list()])
            self._rename_in_other_pages(node, kind, config.name)
        if kind == "spacecraft":
            self._rename_docking_segment(node.config, config)
        node.config = config
        self._applying = True
        try:
            config_list.replace_config(row, config)
        finally:
            self._applying = False
        self.page_tree.set_title(node.item, config.name)

    def _open_model_editor_of(self, node: _FormNode) -> None:
        """A spacecraft page's 3D model tab opens the editor of the list (one
        per spacecraft), once the page's waiting edits are in the list."""
        self.flush_forms()
        if node in self._spacecraft_nodes:
            self.spacecraft_list.open_model_editor(self._spacecraft_nodes.index(node))

    # -- typing in the General page (decision RESP-8) ----------------------------------------
    TYPING_PAUSE_MS = 200  # [ms]

    def _on_text_edited(self) -> None:
        """The name, the epoch or the description changed. A letter that the
        user types is kept at once; the checks and the views that show the
        scenario follow when they pause (:data:`TYPING_PAUSE_MS`), not at
        each letter. Text that the app sets, in a field without the focus, is
        followed at once."""
        self.typing = self.sender().hasFocus() and not self._loading
        if self.typing:
            self._typing_timer.start(self.TYPING_PAUSE_MS)
        try:
            self.changed.emit()
        finally:
            self.typing = False

    def _revalidate_unless_typing(self) -> None:
        if not self.typing:
            self.revalidate()

    def _settle_typing(self) -> None:
        """The checks and the views, now: after a pause, or before a save
        or a run."""
        self._typing_timer.stop()
        self.revalidate()
        self.typing_settled.emit()

    def flush_forms(self) -> None:
        """Apply every live form's waiting edit now (before a save or a run),
        and show an error held while the user typed."""
        self.settle_held()
        if self._typing_timer.isActive():
            self._settle_typing()
        if hasattr(self, "json_view") and not self._applying_json:
            self.json_view.flush()
        forms = [getattr(self, "_environment_form", None)]
        forms += [n.form for n in getattr(self, "_spacecraft_nodes", []) + getattr(self, "_station_nodes", [])]
        for form in forms:
            debounce = form.findChild(_Debounce) if form is not None else None
            if debounce is not None:
                debounce.flush()
        if hasattr(self, "mission_sequence_editor"):
            self.mission_sequence_editor.flush()
        if hasattr(self, "operations_editor"):
            self.operations_editor.flush()
        if hasattr(self, "link_list"):
            self.link_list.flush()
        if hasattr(self, "docking_list"):
            self.docking_list.flush()
        if hasattr(self, "contact_list"):
            self.contact_list.flush()
        if hasattr(self, "payloads_group"):
            self.payloads_group.list.flush()

    # -- the JSON page ---------------------------------------------------------
    def _on_changed_for_json(self) -> None:
        """An edit elsewhere: the JSON page shows it when next shown (now,
        if it is shown), unless the edit came from it."""
        if self._applying_json:
            return
        self._json_stale = True
        if self.json_mode:
            self._refresh_json()

    def _refresh_json(self) -> None:
        if self._json_stale and not self.json_view.dirty:
            self.json_view.show_scenario(self._draft_scenario())
            self._json_stale = False

    def _apply_json(self, scenario: Scenario) -> None:
        """The JSON page's edit: every page shows it, as an edit."""
        self._applying_json = True
        try:
            self.from_scenario(scenario)
            self.changed.emit()
        finally:
            self._applying_json = False

    def _on_json_failed(self, message: str) -> None:
        if message:
            self._form_errors[id(self.json_view)] = message
        else:
            self._form_errors.pop(id(self.json_view), None)
        self.revalidate()

    def show_json(self) -> None:
        self.set_json_mode(True)

    # -- Form · JSON ------------------------------------------------------------
    def _build_mode_toggle(self) -> QFrame:
        """Form · JSON, a segmented control (as the orbit type's, U-14)."""
        toggle = QFrame()
        toggle.setObjectName("segmentedControl")
        row = QHBoxLayout(toggle)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        self.mode_group = QButtonGroup(self)
        self.form_button = QPushButton("Form")
        self.form_button.setToolTip("Edit the scenario page by page.")
        self.json_button = QPushButton("JSON")
        self.json_button.setToolTip("Edit the scenario as the text it is saved as. Back to Form applies it, "
                                    "once it is valid.")
        for button in (self.form_button, self.json_button):
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            self.mode_group.addButton(button)
            row.addWidget(button)
        self.form_button.setChecked(True)
        self.mode_group.buttonClicked.connect(lambda button: self.set_json_mode(button is self.json_button))
        return toggle

    @property
    def json_mode(self) -> bool:
        """The JSON text is shown in place of the tree."""
        return self.mode_stack.currentWidget() is self.json_page

    def set_json_mode(self, on: bool) -> bool:
        """Show the JSON text (``on``) or the form. Back to the form applies a
        waiting edit first; text that does not apply keeps JSON mode, its
        problem in the banner (False is returned)."""
        if on != self.json_mode:
            if on:
                self._refresh_json()
                self.mode_stack.setCurrentWidget(self.json_page)
            else:
                self.json_view.flush()
                if self.json_view.dirty:  # still not applied: it does not parse or validate
                    self.json_button.setChecked(True)
                    self.json_view.edit.setFocus()
                    return False
                self.mode_stack.setCurrentWidget(self.page_tree)
            self.mode_changed.emit(on)
        (self.json_button if on else self.form_button).setChecked(True)
        return True

    def _on_json_discarded(self) -> None:
        """The JSON's unapplied edit dropped: the scenario's own text again."""
        self._json_stale = True
        self._refresh_json()

    # -- going to a node ------------------------------------------------------
    def show_scenario_page(self) -> None:
        self.page_tree.tree.setCurrentItem(self.scenario_item)

    def is_editor_page(self, page) -> bool:
        """Whether ``page`` is one of the editor's own (not Templates or an
        analysis, which MainWindow adds)."""
        return page in (self.scenario_page, self.environment_page, self.spacecraft_page, self.ground_station_page,
                        self.links_page, self.docking_page, self.contact_page, self.payloads_page, self.ground_link_page, self.cfs_page,
                        self.mission_sequence_page, self.monte_carlo_page, self.sweep_page, self.solve_page,
                        self.assumptions_page, self.json_page) or self._node_of(page) is not None or self.operations_editor.owns(page)

    def _show_node(self, nodes: list, row: int):
        node = nodes[row]
        self.page_tree.tree.setCurrentItem(node.item)
        if node.form is None:
            self._build_form(node)
        return node

    def show_spacecraft(self, row: int) -> None:
        """The page of spacecraft ``row``: Edit and a double-click in the
        Spacecraft list."""
        self._show_node(self._spacecraft_nodes, row)

    def show_station(self, row: int) -> None:
        self._show_node(self._station_nodes, row)

    def show_thermal_model(self, name: str) -> bool:
        """Spacecraft ``name``'s Thermal model section (thermal review
        TH-02): the tree's node and the editor. False for no such
        spacecraft."""
        rows = [node.config.name for node in self._spacecraft_nodes]
        if name not in rows:
            return False
        node = self._spacecraft_nodes[rows.index(name)]
        if not self.page_tree.show_section(node.item, THERMAL_TAB):
            self._show_node(self._spacecraft_nodes, rows.index(name))
        return True

    def thermal_form(self, name: str):
        """Spacecraft ``name``'s live form, built through its Thermal model
        section, or None for no such spacecraft. The Thermal area's Model
        page shows that section's page (thermal coherence review S2,
        TC-07): one editor, which moves; a form built again (an edit made
        outside it, Undo) is a new one, and its ``destroyed`` says so."""
        return self.section_form(name, THERMAL_TAB)

    def section_form(self, name: str, section: str):
        """Spacecraft ``name``'s live form, built through its section
        ``section`` (a title of ``spacecraft_editor.TAB_TITLES``), or None
        for no such spacecraft. A workspace's borrowed section page shows
        that section (``workspace_kit.BorrowedSectionPage``, workspaces
        review 2026-12, wave 3): one editor, which moves."""
        node = next((n for n in self._spacecraft_nodes if n.config.name == name), None)
        if node is None:
            return None
        if node.form is None:
            self._build_form(node)
        node.form.build_sections(section)
        return node.form

    def _on_attitude_mode_requested(self) -> None:
        """A spacecraft's Thermal model section in orbit-only mode asked for
        Full attitude (thermal review TH-03). After the click: the new mode
        rebuilds the spacecraft's node and its form, the button's own."""
        QTimer.singleShot(0, self, self._switch_to_full_attitude)

    def _on_satellite_requested(self, node: _FormNode) -> None:
        """Choose another satellite... on a spacecraft's 3D model page. After
        the click: the swap builds the page again, the button's own."""
        def swap() -> None:
            self.flush_forms()  # an edit still waiting goes in first
            if node in self._spacecraft_nodes and id(node) not in self._form_errors:
                self.spacecraft_list.swap_satellite(self._spacecraft_nodes.index(node))
        QTimer.singleShot(0, self, swap)

    def _on_satellite_save_requested(self, node: _FormNode) -> None:
        """Save to gallery... on a spacecraft's 3D model page."""
        if node in self._spacecraft_nodes:
            self.spacecraft_list.save_satellite(self._spacecraft_nodes.index(node))

    def _satellite_to_save(self, row: int) -> tuple[str, str]:
        """The title of the satellite that spacecraft ``row`` was made of,
        and the problem of its page, which then shows more than the
        spacecraft has; each "" for none."""
        node = self._spacecraft_nodes[row]
        made_of = next((record.preset for record in self._presets if record.spacecraft == node.config.name), "")
        return made_of, self.problem_display(self._form_errors.get(id(node), ""))

    def _scenario_setup(self) -> satellite_gallery.Setup:
        """The settings that the satellite gallery compares with what a satellite needs."""
        self.flush_forms()
        return satellite_gallery.Setup(self.simulation_mode_combo.currentData() == "orbit_only", self._gravity,
                                       self._sim_settings)

    def _set_up_scenario(self, setup: satellite_gallery.Setup) -> None:
        """What was ticked in the gallery, before its satellite comes: one undo step with it."""
        if (setup.gravity, setup.sim_settings) != (self._gravity, self._sim_settings):
            self._gravity, self._sim_settings = setup.gravity, setup.sim_settings
            self._rebuild_environment_form()
        if not setup.orbit_only:
            self.simulation_mode_combo.setCurrentIndex(self.simulation_mode_combo.findData("full_attitude"))

    def _problem_with(self, row: int | None, spacecraft, setup: satellite_gallery.Setup) -> str:
        """What would be wrong in the scenario with ``spacecraft`` in
        ``row`` (None: added) and the settings ``setup``, and is not now."""
        def problem(scenario) -> str:
            try:
                scenario.validate()
            except ScenarioValidationError as exc:
                return self.problem_display(str(exc))
            return ""

        now = self._draft_scenario()
        others = list(now.spacecraft)
        then = copy.copy(now)
        then.spacecraft = [*others, spacecraft] if row is None else [*others[:row], spacecraft, *others[row + 1:]]
        then.gravity, then.sim_settings = setup.gravity, setup.sim_settings
        then.simulation_mode = "orbit_only" if setup.orbit_only else "full_attitude"
        found = problem(then)
        return "" if found == problem(now) else found

    def _switch_to_full_attitude(self) -> None:
        combo = self.simulation_mode_combo
        if combo.currentData() == "full_attitude":
            return
        combo.setCurrentIndex(combo.findData("full_attitude"))
        show_toast(self.window(), "Simulation mode: Full attitude. The thermal model can be edited now "
                                  "(Undo brings Orbit only back).", kind="info")

    def show_spacecraft_problem(self, name: str, path: str = "", message: str = "") -> None:
        """The page of spacecraft ``name``, at the problem ``message`` about
        its field ``path`` (Problems, U-12). The ground link and
        cFS have a page each, for all spacecraft."""
        own = {"ground_link": (self.ground_link_item, self.ground_link_editor), "cfs": (self.cfs_item, self.cfs_editor)}
        if (section := path.split(".")[0]) in own:
            item, page = own[section]
            self.page_tree.tree.setCurrentItem(item)
            page.show_problem(name, message)
            return
        rows = [node.config.name for node in self._spacecraft_nodes]
        if name in rows:
            node = self._show_node(self._spacecraft_nodes, rows.index(name))
            if message:
                node.form.show_problem(path, message)

    def show_station_problem(self, name: str, path: str = "", message: str = "") -> None:
        rows = [node.config.name for node in self._station_nodes]
        if name in rows:
            node = self._show_node(self._station_nodes, rows.index(name))
            if message:
                node.form.show_problem(path, message)

    def show_field(self, location) -> bool:
        """The page of the field at ``location`` (a
        ``problem_location.ProblemLocation``), with its widget shown and
        focused: the Trace panel's **Go to** (slice TR-R1a-12). False when
        only the page could be shown (a field without a widget of its own,
        or an unknown object)."""
        widget = None
        if location.area == SCENARIO:
            self.show_scenario_page()
            widget = self.field_widget(location.path)
        elif location.area == PROPAGATION:
            self.page_tree.tree.setCurrentItem(self.environment_item)
            form = self._environment_form
            widget = form.field_widget(location.path) if form is not None else None
        elif location.area in (SPACECRAFT, GROUND_STATION):
            nodes = self._spacecraft_nodes if location.area == SPACECRAFT else self._station_nodes
            rows = [node.config.name for node in nodes]
            if location.name not in rows:
                return False
            node = self._show_node(nodes, rows.index(location.name))
            widget = node.form.field_widget(location.path) if location.path else None
        elif location.area == MISSION_SEQUENCE:
            self.show_step(location.path)
        elif location.area == OPERATIONS:
            item = self.page_tree.item_of(self.operations_editor)
            if item is not None:
                self.page_tree.tree.setCurrentItem(item)
        if widget is None:
            return False
        bring_into_view(widget)
        return True

    def show_step(self, path: str) -> None:
        """The Mission sequence page, at the step a problem's ``path`` names
        (``mission_sequence[2].children[0]``)."""
        self.page_tree.tree.setCurrentItem(self.mission_sequence_item)
        self.mission_sequence_editor.show_step(path)

    def edit_propagation_setup(self, path: str = "", message: str = "") -> None:
        """The Environment page, at the problem ``message`` about its field
        ``path`` when given (Problems, U-12)."""
        self.page_tree.tree.setCurrentItem(self.environment_item)
        if message:
            self._environment_form.show_problem(path, message)

    def _update_problem_counts(self, problems=None) -> None:
        """Each node's count of the problems about it, and how many of them
        are warnings; Spacecraft and Ground stations add up their nodes',
        a spacecraft's tab the ones about its fields (once its form is
        built: before, the tab of a field is not known)."""
        problems = self.problems if problems is None else problems
        spacecraft = [node.config.name for node in self._spacecraft_nodes]
        stations = [node.config.name for node in self._station_nodes]
        counts: dict = {}
        warnings: dict = {}
        json_problems = 0  # the JSON text's own, on the toggle's JSON button (it is no node)

        def count(item, severity) -> None:
            counts[id(item)] = counts.get(id(item), 0) + 1
            if severity == "warning":
                warnings[id(item)] = warnings.get(id(item), 0) + 1

        range_boxes = getattr(self, "_range_boxes", {})
        for severity, text in problems:
            if text in range_boxes:
                item = self.page_tree.item_of(range_boxes[text]) if shiboken6.isValid(range_boxes[text]) else None
                if item is not None:
                    count(item, severity)
                    if item.parent() is not None and self.page_tree.section_key(item) is not None:
                        count(item.parent(), severity)  # its spacecraft
                continue
            location = locate(text, spacecraft, stations)
            item = None
            if location is None:
                continue
            if location.area == SCENARIO:
                item = self.scenario_item
            elif location.area == PROPAGATION:
                item = self.environment_item
            elif location.area == SPACECRAFT and location.name in spacecraft:
                node = self._spacecraft_nodes[spacecraft.index(location.name)]
                item = node.item
                # While its sections are still built one by one, the fields of those that are there.
                tab = node.form.tab_of_field(location.path) if node.form is not None else None
                if tab is not None:
                    section = next((s for s in self.page_tree.sections(item) if self.page_tree.section_key(s) == tab),
                                   None)
                    if section is not None:
                        count(section, severity)
            elif location.area == GROUND_STATION and location.name in stations:
                item = self._station_nodes[stations.index(location.name)].item
            elif location.area == MISSION_SEQUENCE:
                item = self.mission_sequence_item
            elif location.area == JSON_VIEW:
                json_problems += 1
            elif location.area == OPERATIONS:
                item = self.operations_editor.item_for(location.path)
                root = self.operations_editor.root_item
                if item is not None and item is not root:
                    count(root, severity)  # the Operations node counts its pages' problems too
            if item is not None:
                count(item, severity)
        for item, _page_widget in self.page_tree.items():
            self.page_tree.set_problem_count(item, counts.get(id(item), 0), warnings.get(id(item), 0))
        for parent, nodes in ((self.spacecraft_item, self._spacecraft_nodes), (self.ground_station_item,
                                                                                self._station_nodes)):
            self.page_tree.set_problem_count(parent, sum(counts.get(id(node.item), 0) for node in nodes),
                                             sum(warnings.get(id(node.item), 0) for node in nodes))
        self.json_button.setText(f"JSON ({json_problems})" if json_problems else "JSON")
        self.json_view.set_problems(problems, spacecraft, stations)  # marked where they are in its text

    # -- (dis)assembly -------------------------------------------------------
    def _on_config_file_changed(self, config_file) -> None:
        """The Assumptions page named another configuration file (or none)."""
        self._config_file = config_file
        if self._environment_form is not None:  # the tolerances it shows come from that file (TR-R4-01)
            self._environment_form.set_configuration(self.assumptions_page)
        self.changed.emit()

    def set_base_dir_provider(self, provider) -> None:
        """``provider`` returns the scenario file's folder, or None while the
        scenario is unsaved: where a 3D model's relative mesh paths start
        (the spacecraft editor and the plausibility checks need it)."""
        self._base_dir_provider = provider
        self.spacecraft_list.set_base_dir_provider(provider)
        self.assumptions_page.set_base_dir_provider(provider)
        self.assumptions_page.refresh()

    def to_scenario(self) -> Scenario:
        """Raises :class:`ScenarioValidationError` with a specific message
        on anything invalid -- callers (Save, Run, the live-validation
        label) all go through this one method.
        """
        self.flush_forms()  # an edit still waiting in a live form counts (a save or a run right after it)
        if self._form_errors:
            raise ScenarioValidationError(next(iter(self._form_errors.values())))
        scenario = self._draft_scenario()
        from ..config import files as config_files

        config_files.attach(scenario, self._base_dir_provider() if self._base_dir_provider else None)
        _validate(scenario)
        return scenario

    def draft_scenario(self) -> Scenario:
        """The scenario as currently edited, NOT validated (undo history)."""
        return self._draft_scenario()

    def _draft_scenario(self) -> Scenario:
        """The scenario as currently edited, NOT validated."""
        scenario = Scenario(
            name=self.name_edit.text().strip(),
            epoch_utc=self.epoch_edit.text().strip(),
            simulation_mode=self.simulation_mode_combo.currentData(),
            description=self.description_edit.toPlainText(),
            gravity=self._gravity,
            sim_settings=self._sim_settings,
            space_weather=self._space_weather,
            spacecraft=self.spacecraft_list.to_list(),
            ground_stations=self.ground_station_list.to_list(),
            links=self.link_list.to_list(),
            dockings=self.docking_list.to_list(),
            contact_studies=self.contact_list.to_list(),
            payloads=self.payloads_group.list.to_section(),
            monte_carlo=self.monte_carlo_group.to_dataclass(),
            mission_sequence=self.mission_sequence_editor.to_command_list(),
            fsw_exports=list(self._fsw_exports),
            config_file=self._config_file,
            scenario_id=self._scenario_id,
        )
        scenario.operations = copy.deepcopy(self._operations)
        scenario.sweep = copy.deepcopy(self.sweep_group.to_dataclass())
        scenario.solve = copy.deepcopy(self.solve_group.to_dataclass())
        scenario.firmware = copy.deepcopy(self._firmware)
        # A mark goes with what it marked: a spacecraft removed, an orbit given another way.
        scenario.value_marks = [copy.copy(mark) for mark in live_value_marks(scenario, self._value_marks)]
        names = {sc.name for sc in scenario.spacecraft}
        scenario.presets = [copy.copy(record) for record in self._presets if record.spacecraft in names]
        scenario.imports = [copy.copy(record) for record in self._imports if record.spacecraft in names]
        scenario.overrides = [copy.deepcopy(override) for override in self._overrides]
        return scenario

    @property
    def scenario_id(self) -> str:
        """The scenario's ID (audit HF-06), "" while it has none."""
        return self._scenario_id

    def set_scenario_id(self, scenario_id: str) -> None:
        """Give the scenario its ID (audit HF-06): not an edit, so the
        scenario stays clean and Undo does not see it; the next save writes it."""
        self._scenario_id = scenario_id

    def set_fsw_exports(self, records: list) -> None:
        """Replaces the recorded flight-software exports (Flight Software
        tab); they have no widget here but must survive every edit."""
        self._fsw_exports = list(records)
        self.changed.emit()

    def set_firmware(self, section) -> None:
        """Replaces the firmware section (Software › Firmware: the New
        Firmware Test wizard); it has no form here but must survive every
        edit (it was dropped on the first edit before, FIL-09)."""
        self._firmware = copy.deepcopy(section)
        self.changed.emit()

    def firmware(self):
        """The firmware section as edited (a copy; None when the scenario has none)."""
        return copy.deepcopy(self._firmware)

    def set_operations(self, section) -> None:
        """Replaces the operations planner's section (Run › Plan: a lock, an
        unlock; Add and Remove operations section). Scenario › Operations
        shows it."""
        self.flush_forms()
        self._operations = copy.deepcopy(section)
        self.operations_editor.set_section(self._operations)
        self.changed.emit()

    def operations(self):
        """The operations section as edited (a copy; None when the scenario has none)."""
        return copy.deepcopy(self._operations)

    def overrides(self) -> list:
        """The scenario's overrides as edited (copies; schema 32)."""
        return [copy.deepcopy(override) for override in self._overrides]

    def set_override(self, override) -> None:
        """Puts ``override`` in the scenario's overrides, in place of the
        one with the same target, else at the end (Run › Pipeline's
        Override..., slice TR-R6-15)."""
        self.flush_forms()
        kept = next((index for index, old in enumerate(self._overrides) if old.target == override.target), None)
        if kept is None:
            self._overrides.append(copy.deepcopy(override))
        else:
            self._overrides[kept] = copy.deepcopy(override)
        self.changed.emit()
        self.revalidate()

    def remove_override(self, target: str) -> bool:
        """Removes the override of ``target``; True when there was one."""
        self.flush_forms()
        count = len(self._overrides)
        self._overrides = [override for override in self._overrides if override.target != target]
        if len(self._overrides) == count:
            return False
        self.changed.emit()
        self.revalidate()
        return True

    def has_operations(self) -> bool:
        return self._operations is not None

    def add_operations_section(self) -> bool:
        """Add operations section: a new section (a day from the epoch, every
        spacecraft planned) and its page. False when there is one already."""
        if self._operations is not None:
            self.operations_editor.show()
            return False
        self.set_operations(default_section(self._draft_scenario()))
        self.operations_editor.show()
        return True

    def remove_operations_section(self) -> None:
        """Remove operations section (Undo brings it back)."""
        if self._operations is not None:
            self.set_operations(None)
            show_toast(self.window(), "Removed the operations section (Undo brings it back)", kind="info")

    def show_operations(self, page: str = "") -> bool:
        """The Operations node's page ``page`` ("activity_types", "targets",
        "requests", "stations", "spacecraft", "what_if", "scheduler",
        "verification"; "" the Operations page); False without a section."""
        editor = self.operations_editor
        if not editor.present:
            return False
        target = {"scheduler": getattr(editor, "scheduler_page", None),
                  "verification": getattr(editor, "verification_page", None)}.get(page)
        editor.show(target or editor.list_pages.get(page) or editor.overview)
        return True

    def show_operations_problem(self, path: str, message: str) -> None:
        """Problems: the operations page, row and field ``path`` names."""
        if self.operations_editor.present:
            self.operations_editor.show_problem(path, message)

    def _on_operations_edited(self, section) -> None:
        """An edit on a page of Scenario › Operations."""
        self._operations = section
        self.changed.emit()

    def _on_operations_form_error(self, message: str) -> None:
        key = id(self.operations_editor)
        if message:
            self._form_errors[key] = message
        else:
            self._form_errors.pop(key, None)
        self.revalidate()

    def _sync_operations(self) -> None:
        """After any edit: Scenario › Operations shows the section (a renamed
        spacecraft or station followed into it)."""
        if hasattr(self, "operations_editor"):
            self.operations_editor.set_section(self._operations)

    def set_flight_software(self, spacecraft: str, section) -> bool:
        """Replaces the ``flight_software`` section of the spacecraft named
        ``spacecraft`` (Software › Modules and modes, slice SW-22; None
        removes it), as :meth:`set_budgets`."""
        return self._set_spacecraft_section(spacecraft, "flight_software", section)

    def set_ground_link(self, spacecraft: str, section) -> bool:
        """Replaces the ``ground_link`` section of the spacecraft named
        ``spacecraft`` (the page Ground link; None removes it)."""
        return self._set_spacecraft_section(spacecraft, "ground_link", section)

    def set_cfs(self, spacecraft: str, section) -> bool:
        """Replaces the ``cfs`` section of the spacecraft named
        ``spacecraft`` (the page NASA cFS; None removes it)."""
        return self._set_spacecraft_section(spacecraft, "cfs", section)

    def set_budgets(self, spacecraft: str, section) -> bool:
        """Replaces the ``budgets`` section of the spacecraft named
        ``spacecraft`` (the Budgets area's Equipment page; None removes it).
        False when there is no such spacecraft."""
        return self._set_spacecraft_section(spacecraft, "budgets", section)

    def _set_spacecraft_section(self, spacecraft: str, name: str, section) -> bool:
        """Replace a section that the spacecraft's form has no field for:
        its page is built again from the new config, as after an edit of its
        3D model. The edit is checked, saved and undone as any other. False
        when there is no such spacecraft."""
        self.flush_forms()  # an edit still waiting in the spacecraft's form goes in first
        configs = self.spacecraft_list.to_list()
        row = next((index for index, config in enumerate(configs) if config.name == spacecraft), None)
        if row is None:
            return False
        config = copy.copy(configs[row])
        if name == "budgets":
            self._follow_renamed_mode(spacecraft, config.budgets, section)
        setattr(config, name, copy.deepcopy(section))
        self.spacecraft_list.replace_config(row, config)
        return True

    def _follow_renamed_mode(self, spacecraft: str, before, after) -> None:
        """A system mode renamed between the sections ``before`` and
        ``after``: the Mission Sequence's steps that set it follow, in the
        same edit."""
        renamed = power_modes.renamed_mode(before, after)
        if renamed is None:
            return
        commands = self.mission_sequence_editor.to_command_list()
        if not power_modes.rename_mode(commands, spacecraft, *renamed):
            return
        blocked = self.mission_sequence_editor.blockSignals(True)  # one edit: replace_config tells of it
        try:
            self.mission_sequence_editor.from_command_list(commands)
        finally:
            self.mission_sequence_editor.blockSignals(blocked)

    def _run_power_modes(self) -> dict:
        """spacecraft -> its system modes, of those whose run follows the
        power budget (a power mode step sets one)."""
        return {sc.name: [mode.name for mode in sc.budgets.modes] for sc in self.spacecraft_list.to_list()
                if sc.budgets is not None and sc.budgets.run is not None}

    def _expected_series_names(self) -> list[str]:
        try:
            return expected_series_names(self._draft_scenario())
        except Exception:  # noqa: BLE001 -- a half-edited form must never break the command dialog
            return []

    def from_scenario(self, scenario: Scenario, keep_forms: bool = False) -> None:
        """Show ``scenario``. ``keep_forms`` (Undo, Redo): when what the
        live forms share is the same, a form whose own part of the scenario
        is the same stays as it is; else every form is built again (decision
        RESP-5)."""
        # Each field set below is an edit that validated the whole scenario
        # (four times per file opened, 55 ms): once, when every field is in.
        loading, self._loading = self._loading, True
        now = (self.spacecraft_list.to_list(), self.ground_station_list.to_list(),
               self.simulation_mode_combo.currentData(), self._gravity, self._sim_settings, self._space_weather,
               self._config_file)
        self._restoring = keep_forms and _shared_by_forms(*now) == _shared_by_forms(
            scenario.spacecraft, scenario.ground_stations, scenario.simulation_mode, scenario.gravity,
            scenario.sim_settings, scenario.space_weather, scenario.config_file)
        try:
            self._fill_from(scenario)
        finally:
            self._loading, self._restoring = loading, False
        opening, self.opening = self.opening, True
        try:
            self.revalidate()
        finally:
            self.opening = opening

    @property
    def filling(self) -> bool:
        """:meth:`from_scenario` is setting the fields: ``changed`` comes for each of them."""
        return self._loading

    def _convert_epoch_to_utc(self) -> None:
        """The epoch field was left: an epoch with a UTC offset
        ("2030-01-01T08:30:00+02:00") becomes the same moment in UTC
        ("2030-01-01T06:30:00Z"), and the note says what was typed. Text in
        UTC, without an offset, or that does not parse stays as typed
        (Problems names an unreadable one). Audit 2026-12 HF-08."""
        typed = self.epoch_edit.text().strip()
        if not typed or typed[-1:] in ("Z", "z"):
            return
        try:
            offset = datetime.fromisoformat(typed).utcoffset()
            moment = parse_epoch_utc(typed)
        except (ValueError, TypeError):
            return
        if offset is None:
            return
        converted = moment.isoformat() + "Z"
        sign, offset = ("-", -offset) if offset.total_seconds() < 0 else ("+", offset)
        hours, rest = divmod(int(offset.total_seconds()), 3600)
        offset_text = f"{sign}{hours:02d}:{rest // 60:02d}"
        self._epoch_converted_to = converted
        self.epoch_edit.setText(converted)
        self.epoch_note.setText(f"Converted to UTC from {typed} (UTC offset {offset_text}).")
        self._epoch_form.setRowVisible(self.epoch_note, True)

    def _on_epoch_text_changed(self, text: str) -> None:
        """The next edit of the epoch: the conversion note has said its piece."""
        if text != self._epoch_converted_to and not self.epoch_note.isHidden():
            self._epoch_converted_to = ""
            self.epoch_note.setText("")
            self._epoch_form.setRowVisible(self.epoch_note, False)

    def _fill_from(self, scenario: Scenario) -> None:
        self.name_edit.setText(scenario.name)
        self.name_edit.setCursorPosition(0)  # a long name otherwise opens scrolled to its END
        self.epoch_edit.setText(scenario.epoch_utc)
        mode_index = self.simulation_mode_combo.findData(scenario.simulation_mode)
        if mode_index >= 0:
            self.simulation_mode_combo.setCurrentIndex(mode_index)
        self.description_edit.setPlainText(scenario.description)

        self._gravity = scenario.gravity
        self._sim_settings = scenario.sim_settings
        self._space_weather = scenario.space_weather
        form = self._environment_form
        if form is None or not (self._restoring and self._settled(form, self._environment_debounce, id(form))):
            self._rebuild_environment_form()

        self.spacecraft_list.from_list(scenario.spacecraft)
        self.ground_station_list.from_list(scenario.ground_stations)
        self._refresh_link_choices()
        self.link_list.from_list(list(getattr(scenario, "links", [])))
        self.docking_list.from_list(list(getattr(scenario, "dockings", [])))
        self.contact_list.from_list(list(getattr(scenario, "contact_studies", [])))
        self.payloads_group.list.from_section(copy.deepcopy(getattr(scenario, "payloads", None)))
        self._refresh_monte_carlo_spacecraft_names()
        self.monte_carlo_group.from_dataclass(scenario.monte_carlo)
        self.mission_sequence_editor.from_command_list(scenario.mission_sequence)
        self._show_sequence_length()  # the Environment form was built before the sequence was filled
        self._fsw_exports = list(scenario.fsw_exports)
        self._operations = copy.deepcopy(getattr(scenario, "operations", None))
        self.operations_editor.set_section(self._operations)
        self.sweep_group.from_dataclass(copy.deepcopy(getattr(scenario, "sweep", None)))
        self.solve_group.from_dataclass(copy.deepcopy(getattr(scenario, "solve", None)))
        self._refresh_sweep_targets()
        self._refresh_solve_targets()
        self._firmware = copy.deepcopy(getattr(scenario, "firmware", None))
        self._value_marks = [copy.copy(mark) for mark in scenario.value_marks]
        self._presets = [copy.copy(record) for record in scenario.presets]
        self._imports = [copy.copy(record) for record in scenario.imports]
        self._overrides = [copy.deepcopy(override) for override in getattr(scenario, "overrides", [])]
        self._config_file = scenario.config_file
        self._scenario_id = scenario.scenario_id
        self.assumptions_page.set_config_file(scenario.config_file)
        if not self._applying_json:  # another scenario: the JSON page forgets an edit it held
            self.json_view.reset()
            self._form_errors.pop(id(self.json_view), None)
            self._json_stale = True
            if self.json_mode:
                self._refresh_json()

    def reset_to_default(self) -> None:
        """A blank scenario: no spacecraft, in Orbit only (the user's decision
        of 2026-10-21: the simplest mode first; the Scenario page's guide
        shows that it is not the only one)."""
        self.from_scenario(Scenario(
            name="new scenario",
            epoch_utc="2030-01-01T00:00:00",
            spacecraft=[],
            simulation_mode="orbit_only",
        ))
        self.mission_guide.set_expanded(True)

    def _on_guide_go_to(self, target: str) -> None:
        """A button of the Scenario page's guide: its page, or the mode."""
        items = {mission_guide.ENVIRONMENT: self.environment_item, mission_guide.SPACECRAFT: self.spacecraft_item,
                 mission_guide.GROUND_STATIONS: self.ground_station_item,
                 mission_guide.MISSION_SEQUENCE: self.mission_sequence_item,
                 mission_guide.MONTE_CARLO: self.monte_carlo_item}
        if target in items:
            self.page_tree.tree.setCurrentItem(items[target])
        elif target == mission_guide.FULL_ATTITUDE:
            self.simulation_mode_combo.setCurrentIndex(self.simulation_mode_combo.findData("full_attitude"))
        else:
            self.navigate_requested.emit(target)

    # The scenario's own fields, by their path in Scenario, and the label
    # their messages use (docs/ux-audit.md U-12).
    _FIELDS = {"name": ("name_edit", "Name"), "epoch_utc": ("epoch_edit", "Epoch (UTC)"),
               "simulation_mode": ("simulation_mode_combo", "Simulation mode"),
               "description": ("description_edit", "Description")}

    def field_widget(self, path: str):
        """The editor's widget for a scenario field ("epoch_utc"), or None."""
        entry = self._FIELDS.get(path)
        return getattr(self, entry[0]) if entry else None

    def focus_field(self, path: str) -> bool:
        """Show and focus the field at ``path``; whether there is one."""
        widget = self.field_widget(path)
        if widget is not None:
            self.show_scenario_page()
            bring_into_view(widget)
        return widget is not None

    def _spacecraft_and_station_names(self):
        return ([sc.name for sc in self.spacecraft_list.to_list()],
                [gs.name for gs in self.ground_station_list.to_list()])

    def problem_display(self, text: str) -> str:
        """``text`` as the banner, Problems and the field show it: with the
        labels of the form that edits it in place of its field codes
        ("Epoch (UTC) '2030-13-45T99:00:00' is not ...", not
        "scenario.epoch_utc ..."; "my-sat: Station keeping: Reboost thrust
        [N] must be > 0", not "my-sat: station_keeping.thrust_n ...")."""
        location = locate(text, *self._spacecraft_and_station_names())
        if location is not None and location.area == SCENARIO and location.path in self._FIELDS:
            return self._FIELDS[location.path][1] + text[len("scenario." + location.path):]
        if text.startswith("monte_carlo."):
            return self.monte_carlo_group.problem_text(text)
        if text.startswith("sweep"):
            return self.sweep_group.problem_text(text)
        if text.startswith("solve"):
            return self.solve_group.problem_text(text)
        if location is None:
            return text
        if location.area == PROPAGATION and self._environment_form is not None:
            return self._environment_form.problem_text(text)
        if location.area == OPERATIONS:
            return self.operations_editor.problem_text(text)
        if location.area in (SPACECRAFT, GROUND_STATION):
            prefix = f"{location.name}: "
            return prefix + self._labels_form(location.area, location.name).problem_text(text[len(prefix):])
        return text

    def _environment_title(self, code: str) -> str:
        """The Environment form's title for ``code`` ("sim_settings.duration_days"),
        or "": a spacecraft's message can name the scenario's settings."""
        return self._environment_form.field_title(code) if self._environment_form is not None else ""

    def _labels_form(self, area: str, name: str):
        """The form whose labels a message about the spacecraft or station
        ``name`` uses: its node's, else one built for its labels only."""
        nodes = self._spacecraft_nodes if area == SPACECRAFT else self._station_nodes
        for node in nodes:
            if node.form is not None and node.config.name == name:
                return node.form
        form = self._label_forms.get(area)
        if form is None:
            if area == SPACECRAFT:  # its titles only: no form kept (1,000 hidden widgets every theme switch restyled)
                form = SpacecraftLabels(other_titles=self._environment_title)
            else:
                from .ground_station_editor import GroundStationEditorDialog

                form = GroundStationEditorDialog(parent=self, embedded=True)  # never shown: no window to size (M9)
                form.hide()
            self._label_forms[area] = form
        return form

    def _show_field_problem(self, text: str) -> None:
        """Mark the scenario field ``text`` is about and show it under it;
        clear the field marked before."""
        marked = getattr(self, "_marked_field", None)
        if marked is not None:
            clear_field_error(marked)
            self._marked_field = None
        location = locate(text, *self._spacecraft_and_station_names()) if text else None
        widget = self.field_widget(location.path) if location is not None and location.area == SCENARIO else None
        if widget is not None:
            show_field_error(widget, self.problem_display(text))
            self._marked_field = widget

    def revalidate(self) -> None:
        """Validate the scenario and list every problem: each live form's,
        and the scenario's own as the forms last applied it, so an edit
        waiting to be fixed in one form never hides a problem elsewhere."""
        if self._loading:
            return
        warnings = []
        self.flush_forms()
        errors = list(self._form_errors.values())
        scenario = self._draft_scenario()
        self._show_force_model(scenario)
        try:
            _validate(scenario)
        except ScenarioValidationError as exc:
            errors.append(problem_text(exc))  # with its rule, when it has one (Phase 5a)
        # A form's problem can also be the scenario's: listed once, with its rule if either has one.
        unique: dict[str, str] = {}
        for error in errors:
            if error not in unique or explanation_lines(error):
                unique[error] = error
        errors = list(unique.values())
        range_errors, range_warnings = self._range_problems()
        problems = [("error", error) for error in errors + range_errors]
        if errors:
            location_names = self._spacecraft_and_station_names()
            field_error = next((error for error in errors if (location := locate(error, *location_names)) is not None
                                and location.area == SCENARIO), "")
            self._show_field_problem(field_error)
        else:
            self._show_field_problem("")
        # The warnings stay listed while there is an error, under it (UI audit UI-50: they went with the
        # first error). A check that could not run on the scenario with its error says nothing of use:
        # its "check not run" line is left out until the error is fixed.
        base_dir = self._base_dir_provider() if self._base_dir_provider else None
        warnings = [warning for warning in plausibility_warnings(scenario, base_dir=base_dir)
                    if not errors or getattr(warning, "rule_id", "") != "check.not_run"]
        warnings = range_warnings + warnings
        errors += range_errors
        self.problems = problems + [("warning", warning) for warning in warnings]
        self.operations_editor.show_problems(self.problems)  # its fields marked where they are
        self.mission_guide.update_state(len(scenario.spacecraft), len(scenario.ground_stations), valid=not errors,
                                        orbit_only=self.simulation_mode_combo.currentData() == "orbit_only",
                                        run_hours=scenario.sim_settings.duration_days * 24.0)  # [h]
        self._update_problem_counts()
        self._value_marks = list(scenario.value_marks)  # those that went with what they marked are gone
        self._presets = list(scenario.presets)
        self._imports = list(scenario.imports)
        self._show_value_marks(scenario)
        self.problems_changed.emit(self.problem_rows())

    # -- computed and overridden values (Phase 5b) ------------------------

    def _on_value_computed(self, node: _FormNode, path: str, value: float, source: str) -> None:
        """A form's button computed ``path``'s value: marked computed, in
        place of any mark it had."""
        full = f"spacecraft[{node.config.name}].{path}"
        self._value_marks = put_value_marks(self._value_marks, [ValueMark(
            full, "computed", value, source, time_utc=datetime.now(UTC).isoformat(timespec="seconds"))])
        self.changed.emit()

    def _on_preset_used(self, record) -> None:
        """A spacecraft added from a preset: its record, in place of an
        earlier one for that name."""
        self._presets = [r for r in self._presets if r.spacecraft != record.spacecraft] + [record]

    def _on_import_recorded(self, record) -> None:
        """A 3D model (IDM-CIC) or an orbit (CCSDS OPM or OMM) imported from
        a file: its record, in place of an earlier one of that spacecraft and
        target."""
        self._imports = [r for r in self._imports
                         if (r.spacecraft, r.target) != (record.spacecraft, record.target)] + [record]

    def _on_value_marks_made(self, marks: list) -> None:
        """A generator's computed values (the Walker constellation), kept
        in place of earlier marks of the same values."""
        self._value_marks = put_value_marks(self._value_marks, marks)

    def _on_reason_requested(self, node: _FormNode, path: str) -> None:
        """Give a reason... for an edited computed value: asked for, and the
        value then marked overridden."""
        from PySide6.QtWidgets import QInputDialog

        full = f"spacecraft[{node.config.name}].{path}"
        mark = next((m for m in self._value_marks if m.path == full), None)
        if mark is None:
            return
        self.flush_forms()
        try:
            record, name = resolve_value_path(self._draft_scenario(), full)
            used = getattr(record, name)
        except ValueError:
            return
        reason, ok = QInputDialog.getMultiLineText(
            self, "Why this value?",
            f"{full}\nComputed: {mark.value:g} ({mark.source})\nUsed: {used:g}\n\n"
            "Why does the value used replace the computed one? The reason is kept with the scenario and in "
            "every run's provenance.")
        if not ok or not reason.strip():
            return
        mark.state, mark.reason = "overridden", reason.strip()
        mark.time_utc = datetime.now(UTC).isoformat(timespec="seconds")
        self.changed.emit()
        self.revalidate()

    def _show_value_marks(self, scenario: Scenario) -> None:
        """Each built spacecraft form's notes, from ``scenario``'s marks."""
        for node in self._spacecraft_nodes:
            if node.form is None:
                continue
            prefix = f"spacecraft[{node.config.name}]."
            shown = {}
            for mark in scenario.value_marks:
                if mark.path.startswith(prefix):
                    record, name = resolve_value_path(scenario, mark.path)
                    shown[mark.path[len(prefix):]] = (value_mark_status(scenario, mark), mark, getattr(record, name),
                                                      consequences(scenario, mark))
            node.form.show_value_marks(shown)
            record = next((r for r in scenario.presets if r.spacecraft == node.config.name), None)
            node.form.show_preset(record, preset_status(scenario, record) if record is not None else None)

    def _range_owner(self, box) -> str:
        """Who a box's value belongs to, as its message starts."""
        node = next((n for n in self._spacecraft_nodes + self._station_nodes if n.holder.isAncestorOf(box)), None)
        if node is not None:
            return node.config.name
        if self.mission_sequence_page.isAncestorOf(box):
            item = self.mission_sequence_editor.tree.currentItem()
            return self.mission_sequence_editor.path_of(item) if item is not None else "mission_sequence"
        if self.operations_editor.owns_widget(box):
            return "Operations"
        for page, owner in ((self.environment_page, "Environment"), (self.monte_carlo_page, "Monte Carlo"),
                            (self.sweep_page, "Sweep"), (self.solve_page, "Solve")):
            if page.isAncestorOf(box):
                return owner
        return "Scenario"

    def _range_problems(self) -> tuple[list, list]:
        """``(errors, warnings)`` of the values the boxes hold but do not
        show as they are (gui/widgets.py).

        A value from the file outside its box's range is kept and said: the
        box is marked, and each is a warning in Problems that opens it.
        A value typed outside the range, or typed with an ambiguous comma
        ("6,928"), is an error (audit 2026-12, HF-03 and HF-04): nobody chose
        to keep it, so Run stays off until the field is corrected. Only
        forms shown so far are checked (a spacecraft's form is built when
        its page is first shown)."""
        found = {}
        errors = []
        for box in typed_problem_boxes(self):
            label = field_label(box) or "a field"
            text = f"{self._range_owner(box)}: {label}: {box.typed_problem()}"
            found[text] = box
            errors.append(text)
        for box in out_of_range_boxes(self):
            if box in found.values():
                continue
            kept = box.out_of_range_value()
            label = field_label(box) or "a field"
            text = (f"{self._range_owner(box)}: {label} is {kept:g} in the file, outside this field's range "
                    f"({box.minimum():g} to {box.maximum():g}): the box shows {box.text()}, the scenario keeps "
                    f"{kept:g} until you change it")
            found[text] = box
        for box in getattr(self, "_range_boxes", {}).values():
            if shiboken6.isValid(box) and box not in found.values():  # not when its form was rebuilt
                clear_field_error(box)
        for text, box in found.items():
            if text in errors:
                show_field_error(box, text)
            elif box.property("state") != "error":  # an error marked on the same field stays the one shown
                show_field_error(box, text, warning=True)
        self._range_boxes = found
        return errors, [text for text in found if text not in errors]

    def _on_step_form_shown(self, form) -> None:
        """A step's form: check its values, and drop the last one's warnings."""
        if out_of_range_boxes(form) or getattr(self, "_range_boxes", {}):
            self.revalidate()

    def show_range_problem(self, text: str) -> bool:
        """Open the field an out-of-range warning is about; whether it is one."""
        box = getattr(self, "_range_boxes", {}).get(text)
        if box is None or not shiboken6.isValid(box):
            return False
        if self.mission_sequence_page.isAncestorOf(box):
            self.page_tree.tree.setCurrentItem(self.mission_sequence_item)
        else:
            self.page_tree.show_page(box)
        bring_into_view(box)
        return True

    def problem_rows(self) -> list:
        """The problems as the Problems dock lists them: ``(severity, text,
        shown text)``."""
        return [(severity, text, self.problem_display(text)) for severity, text in self.problems]
