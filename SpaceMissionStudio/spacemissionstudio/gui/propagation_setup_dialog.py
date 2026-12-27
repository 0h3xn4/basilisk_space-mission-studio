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

"""PropagationSetupDialog: one dedicated window for everything that governs
HOW a scenario's orbits propagate -- central body, gravity model (point
-mass vs. spherical harmonics, third-body point-mass perturbers), the
integrator/step/duration, and the space-weather source that drives
atmospheric drag. Previously these lived as three separate, always-visible
group boxes inline in the main scenario form; user feedback specifically
asked for "a full and comprehensive propagate setup window" plus the
ability to switch each perturbation on/off individually.

Every perturbation this app actually wires up in ``engine.service`` gets
its own explicit enable control here:

* spherical-harmonics gravity -- ``enable_harmonics_check`` (new; see its
  own comment below for why it's a GUI-only concept, not a new schema
  field)
* third-body point-mass gravity -- one checkbox per body in
  ``third_body_list`` (existing, moved here unchanged)
* atmospheric drag / solar radiation pressure -- these are PER
  -SPACECRAFT, not scenario-wide (a spacecraft's own cross-section/
  coefficient are needed either way), so they stay on
  ``gui.spacecraft_editor.SpacecraftEditorDialog``'s "Mass and drag" tab
  (``enable_drag``/``enable_srp``) -- already present, and already
  reachable in "orbit_only" (cannonball) mode since that tab is never
  hidden for that mode. Real user report: this wasn't discoverable --
  looking for SRP specifically in THIS dialog and not finding it read as
  "SRP isn't supported", not "it's one dialog over". Fixed with an
  explicit ``QLabel`` pointer in the space-weather group below (never
  found by reading this module's own docstring, which the user never
  sees) rather than moving the per-spacecraft fields here, which would
  need a spacecraft-picker of its own and duplicate
  ``SpacecraftEditorDialog``'s existing one.
* atmosphere-model CHOICE (``atmosphere_model_combo``) and the solar
  activity (``forecast_percentile_combo``: nominal, conservative or low,
  NASA MSFC's 50th, 95th or 5th percentile; conservative is ESA AD10's
  operations case) -- see ``schema.scenario.SpaceWeatherConfig``'s own
  docstring (Basilisk has no Jacchia-Roberts model to offer, checked
  directly against its source). This dialog
  makes no network calls -- the sources are "bundled" (CelesTrak data
  shipped with the app) and "local_file" (shown as
  :data:`SPACE_WEATHER_SOURCE_LABELS`) -- but its Local file field
  pre-fills with the path of the most recent
  startup-time fetch (``gui.startup_fetch_dialog``, a real CelesTrak CSV,
  only ever downloaded after the user explicitly agreed to it) when one
  exists and the scenario doesn't already have its own path set; see
  ``engine.spaceweather``'s own "Closed-off/offline policy" docstring.

Construct with the scenario's current ``GravityConfig``/``SimSettings``/
``SpaceWeatherConfig``, then read back the (possibly unchanged) values via
:meth:`to_gravity`/:meth:`to_sim_settings`/:meth:`to_space_weather` after
``exec()`` returns ``Accepted``. Never mutates the dataclasses it was
constructed with -- ``gui.scenario_editor.ScenarioEditorWidget`` only
replaces its own stored copies once the user actually clicks OK.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..config import files, registry
from ..config.registry import ConfigError
from ..engine import atmosphere_tables, scenario_checks
from ..engine.scenario_explainer import FORCE_HEADERS
from ..schema.scenario import (
    ALBEDO_MAPS,
    ATMOSPHERE_MODELS,
    ATMOSPHERE_TABLES,
    EPHEMERIDES,
    GRAVITY_FIELDS,
    INTEGRATOR_TOLERANCE_PARAMETERS,
    MAX_CONSTANT_DENSITY_KG_M3,
    MAX_GRAVITY_DEGREE,
    SMALL_BODY_CENTRAL_BODIES,
    SPACE_WEATHER_ATMOSPHERE_MODELS,
    SUPPORTED_CENTRAL_BODIES,
    SUPPORTED_INTEGRATORS,
    SUPPORTED_SPACE_WEATHER_SOURCES,
    GravityConfig,
    ScenarioValidationError,
    SimSettings,
    SpaceWeatherConfig,
)
from .field_text import body_label, field_title, labelled
from .field_paths import tag
from .feedback import ProblemBanner, bring_into_view, clear_field_error, clear_on_edit, show_field_error
from .problem_location import PROPAGATION, locate
from .model_choice import ModelChoiceField
from .space_weather_file import SpaceWeatherFileView
from .theme import PAGE_INSET, ROW_HEIGHT, set_role
from .value_sheet import NoteList, ValueTable
from .widgets import (ComboBox, NumberField, PreciseDoubleSpinBox, RowHeightDelegate, SpinBox, finish_form, own_tooltip,
                      set_off_reason)

# The Source choices as the form shows them; the scenario file keeps the values (audit 2026-12 UX-15).
SPACE_WEATHER_SOURCE_LABELS = {"bundled": "Bundled with the app", "local_file": "Your own file"}

# The minimum spherical-harmonics degree/order that's actually meaningful
# ("spherical harmonics" starting below this is just point-mass again) --
# used only as a friendly default when the user checks the enable box
# while the degree spinner is still at 0, never enforced as a hard floor
# (GravityConfig.validate() only requires >= 0).
_DEFAULT_HARMONICS_DEGREE = 2
#: The central bodies with a gravity field, and each one's field and highest degree, for the texts below.
_FIELD_BODIES = ", ".join(body_label(body) for body in GRAVITY_FIELDS)
_FIELD_DEGREES = ", ".join(f"{body_label(body)} {degree} ({name})" for body, (name, degree) in GRAVITY_FIELDS.items())

# Wrap width for this dialog's explanatory labels -- keeps the dialog a
# comfortable reading width instead of one label's single-line length.
_CONTENT_WIDTH = 600


def _sentence(text: str) -> str:
    """A warning as a sentence under a field: capital first letter, full stop."""
    text = str(text)
    return text[:1].upper() + text[1:] + ("" if text.endswith(".") else ".")
_NOT_MSIS = ("Off: only NRLMSISE-00 and Jacchia-Roberts read space weather. Choose one of them as the Atmosphere "
             "model to set it.")


_FIXED_STEP = ("Off: {integrator} takes fixed steps, without an error tolerance. Choose rkf45, rkf78 or dp87 to "
               "set one.")
_NO_CONFIGURATION = ("Off: the tolerances are parameters of the project configuration. Name or create a "
                     "configuration file on Scenario › Assumptions to change them here.")


class PropagationSetupDialog(QDialog):
    # A tolerance was written into the project configuration file (slice TR-R4-01).
    configuration_edited = Signal()
    # A force's Go to: the scenario field that sets it (slice TR-R4-03).
    field_requested = Signal(str)
    # A reference-data download the page asks for (the key of engine.reference_data.DOWNLOADS): the main
    # window's Reference data asks first and downloads (decision EPH-3).
    download_requested = Signal(str)

    def __init__(self, gravity: GravityConfig, sim_settings: SimSettings, space_weather: SpaceWeatherConfig,
                 parent=None, embedded: bool = False):
        super().__init__(parent)
        if embedded:  # a page's form (page_tree.embed_dialog): a widget before it has children, not after
            self.setWindowFlags(Qt.WindowType.Widget)
        self.setWindowTitle("Propagation setup")

        layout = QVBoxLayout(self)
        # What is wrong, when the dialog is opened at a problem or OK finds one (U-12).
        self.problem_banner = ProblemBanner()
        layout.addWidget(self.problem_banner)
        self._problem_field = None

        # Everything but the OK/Cancel row lives in a QScrollArea: the
        # three groups together need ~800 px of height, more than a
        # common 768/800 px-tall laptop screen offers -- found by
        # rendering this dialog on an 800 px screen, where the window
        # manager clamped the window and Qt squashed the last group's
        # rows until their text was cut off. Scrolling degrades cleanly
        # instead; on a taller screen the dialog simply opens at full size.
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        if embedded:  # the Environment page: its content at the page inset, inside its scroll area (UI-16)
            layout.setContentsMargins(0, 0, 0, 0)
            content_layout.setContentsMargins(PAGE_INSET, PAGE_INSET, PAGE_INSET, PAGE_INSET)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        if embedded:  # the Environment page: the banner under the form, so it never moves the field typed in (VC-06)
            layout.removeWidget(self.problem_banner)
            layout.addWidget(self.problem_banner)

        intro_label = QLabel(
            "Gravity, perturbations, integrator and space weather for every orbit in this scenario."
        )
        intro_label.setWordWrap(True)
        # A word-wrapped QLabel's sizeHint() reports the width needed to
        # lay the text out on ONE line unless something else constrains
        # it -- without this cap, this label alone stretched the whole
        # dialog to ~1360px wide.
        intro_label.setMaximumWidth(_CONTENT_WIDTH)
        content_layout.addWidget(intro_label)

        content_layout.addWidget(self._build_gravity_group(gravity, sim_settings.ephemeris))
        content_layout.addWidget(self._build_sim_settings_group(sim_settings))
        content_layout.addWidget(self._build_space_weather_group(space_weather))
        content_layout.addWidget(self._build_force_model_group())
        self.duration_days_spin.valueChanged.connect(self.space_weather_file.refresh)
        content_layout.addStretch(1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        # Each widget's scenario field (gui.field_paths, TR-R1a-19).
        for path, name in {**self._FIELD_WIDGETS, "gravity.central_body_degree": "enable_harmonics_check",
                           "gravity.polyhedral_gravity": "polyhedral_gravity_check",
                           "gravity.albedo": "albedo_check"}.items():
            tag(getattr(self, name), path)
        tag(self.central_body_degree_spin, "gravity.central_body_degree")
        if embedded:  # a page's form takes the page's size: measuring the content for a window took 8 ms per open
            finish_form(self)  # units in the fields, optional groups collapse (M4a)
            return

        # A QScrollArea's own sizeHint() is a small arbitrary default, not
        # its content's real size, so size the window from the CONTENT
        # (computed after every group exists), capped to the screen.
        content_hint = content.sizeHint()
        margins = layout.contentsMargins()
        width = content_hint.width() + margins.left() + margins.right() + scroll.verticalScrollBar().sizeHint().width()
        height = (content_hint.height() + buttons.sizeHint().height() + layout.spacing()
                  + margins.top() + margins.bottom())
        screen = self.screen() if self.screen() is not None else QApplication.primaryScreen()
        if screen is not None:
            height = min(height, int(screen.availableGeometry().height() * 0.9))
        finish_form(self)  # units in the fields, optional groups collapse (M4a)
        self.resize(width, height)

    # -- construction ---------------------------------------------------------
    def _build_gravity_group(self, gravity: GravityConfig, ephemeris: str = EPHEMERIDES[0]) -> QGroupBox:
        group = QGroupBox("Gravity")
        form = QFormLayout(group)

        self.central_body_combo = ComboBox()
        for body in SUPPORTED_CENTRAL_BODIES + SMALL_BODY_CENTRAL_BODIES:  # its label shown, its code kept (UI-08)
            self.central_body_combo.addItem(body_label(body), body)
            self.central_body_combo.setItemData(self.central_body_combo.count() - 1, f"central_body: {body}",
                                                Qt.ItemDataRole.ToolTipRole)
        index = self.central_body_combo.findData(gravity.central_body)
        if index >= 0:
            self.central_body_combo.setCurrentIndex(index)
        self.central_body_combo.setToolTip(
            "Which body's gravity dominates this scenario's orbit – every spacecraft's "
            "position/velocity is relative to this body, and it's what 'altitude' means "
            "throughout this app. Changing it also changes which bodies are even available as "
            "third-body perturbers below (a body can't perturb itself)."
        )
        self.central_body_combo.currentIndexChanged.connect(lambda _index: self._on_central_body_changed(
            self.central_body()))
        form.addRow("Central body", self.central_body_combo)

        # Spherical-harmonics gravity: an explicit enable checkbox, SEPARATE
        # from the degree/order value itself -- schema.scenario.GravityConfig
        # still only has ONE field for this (central_body_degree == 0 means
        # point-mass, exactly as before; no schema/migration change), but a
        # bare spin box with no enable control meant unchecking it required
        # zeroing out (and losing) whatever degree/order the user had typed.
        # to_gravity() below folds this checkbox back into that one field.
        self.enable_harmonics_check = QCheckBox("Enable spherical-harmonics gravity")
        self.enable_harmonics_check.setChecked(gravity.central_body_degree > 0)
        self.enable_harmonics_check.toggled.connect(self._on_harmonics_toggled)
        form.addRow(self.enable_harmonics_check)

        self.central_body_degree_spin = SpinBox()
        self.central_body_degree_spin.setRange(0, MAX_GRAVITY_DEGREE)
        self.central_body_degree_spin.setValue(
            gravity.central_body_degree if gravity.central_body_degree > 0 else _DEFAULT_HARMONICS_DEGREE
        )
        self.central_body_degree_spin.setToolTip(
            "How many terms of the real gravity field to include – higher captures finer "
            "mass-distribution detail at the cost of more compute per step. Degree 2 alone "
            "already captures J2 (by far the dominant term); low double digits (e.g. 8-10) is "
            "a common practical choice for most mission-design work.\n"
            "ECSS-E-ST-10-04C 4.2.2a: Earth orbits need degree and order 70 or more. The highest degree depends on "
            f"the central body: {_FIELD_DEGREES}. Jupiter's field has the zonal terms only. "
            "Explain (Scenario › Overview) notes when the degree leaves out more than the SRP acceleration (4.2.1b)."
        )
        form.addRow("Degree/order", self.central_body_degree_spin)
        # The order below the degree (slice TR-R4-11, decision GO-1): "Same as degree" (-1, stored as empty) is a
        # full field, as before; 0 keeps the zonal terms only.
        self.central_body_order_spin = SpinBox()
        self.central_body_order_spin.setRange(-1, self.central_body_degree_spin.value())
        self.central_body_order_spin.setSpecialValueText("Same as degree")
        self.central_body_order_spin.setValue(-1 if gravity.central_body_order is None else gravity.central_body_order)
        self.central_body_order_spin.setToolTip(
            "The highest order of the field's terms, from 0 to the degree. 0 keeps the zonal terms only "
            "(J2, J3, ...), which depend on latitude alone; a higher order adds the terms that depend on longitude "
            "too. Same as degree is the full field.")
        self.central_body_degree_spin.valueChanged.connect(
            lambda degree: self.central_body_order_spin.setMaximum(max(degree, 0)))
        form.addRow("Order", self.central_body_order_spin)

        self.polyhedral_gravity_check = QCheckBox("Gravity from the shape model (small bodies)")
        self.polyhedral_gravity_check.setChecked(gravity.polyhedral_gravity)
        self.polyhedral_gravity_check.setToolTip(
            "A small body's gravity from its shape at constant density (Basilisk's polyhedralGravityModel; "
            "433 Eros: the NEAR shape, 7790 facets) instead of a point mass. Close to an elongated body "
            "like Eros the difference is tens of percent. A simulated day takes about 1.5 minutes of computing "
            "(10 s steps, RKF78).")
        form.addRow(self.polyhedral_gravity_check)

        self.albedo_check = QCheckBox("Reflected sunlight on the sun sensors (albedo)")
        self.albedo_check.setChecked(gravity.albedo)
        self.albedo_check.setToolTip(
            "The sunlight the central body reflects onto the coarse sun sensors (Basilisk's albedo module): "
            "Earth from the CERES 2018 albedo map, Mars from the TES map, 5° × 5° cells. An Earth-facing "
            "sensor can see a quarter of the direct sunlight, which biases a sun heading estimated from "
            "the sensors (template 14). Needs the Sun among the third bodies. Solar panels are not affected "
            "(Basilisk's simpleSolarPanel takes no albedo).")
        form.addRow(self.albedo_check)

        # Check boxes in the form: no framed box, a row each at the table-row height, as tall as its
        # rows (UI audit UI-53).
        self.third_body_list = QListWidget()
        set_role(self.third_body_list, role="checklist")
        self.third_body_list.setFrameShape(QFrame.Shape.NoFrame)
        self.third_body_list.setItemDelegate(RowHeightDelegate(self.third_body_list))
        self.third_body_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.third_body_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.third_body_list.setToolTip(
            "Other bodies whose OWN gravity also pulls on the spacecraft (in addition to the "
            "central body above) – e.g. checking the Sun and the Moon for an Earth-orbiting "
            "spacecraft adds real lunisolar perturbation, which matters more the higher the "
            "orbit (negligible in low LEO, significant at GEO and beyond)."
        )
        form.addRow("Third-body perturbers", self.third_body_list)
        self._refresh_third_body_choices(gravity.third_body_perturbers)
        # The bodies that shadow a spacecraft: a model chosen in the project configuration, offered here
        # where the run uses it (slice TR-R4-20).
        self.shadowing_field = ModelChoiceField("dynamics.shadowing_bodies")
        self.shadowing_field.edited.connect(lambda _choice: self.configuration_edited.emit())
        form.addRow("Shadowing bodies", self.shadowing_field)

        # The planetary ephemeris (sim_settings.ephemeris, decisions EPH-1 and EPH-3): DE440 needs its
        # download, which the note under the field offers.
        self.ephemeris_combo = ComboBox()
        for name, text in (("DE430", "DE430 (JPL 2013, with the app)"), ("DE440", "DE440 (JPL 2020, a download)")):
            self.ephemeris_combo.addItem(text, name)
        self.ephemeris_combo.setCurrentIndex(max(self.ephemeris_combo.findData(ephemeris), 0))
        self.ephemeris_combo.setToolTip(
            "Where the run reads the Sun, the Moon and the planets: their positions for third-body gravity, "
            "eclipses, solar pressure and pointing. DE430 comes with the app; DE440, JPL's newer fit, is a "
            "114 MiB download from NAIF. Both cover 1550 to 2650.")
        self.ephemeris_combo.currentIndexChanged.connect(self.refresh_ephemeris_note)
        form.addRow("Ephemeris", self.ephemeris_combo)
        note_row = QHBoxLayout()
        self.ephemeris_note = QLabel("")
        self.ephemeris_note.setWordWrap(True)
        set_role(self.ephemeris_note, tone="caution")
        self.ephemeris_download_button = QPushButton("Download DE440...")
        self.ephemeris_download_button.setToolTip("Opens Reference data, which asks before it downloads de440.bsp.")
        self.ephemeris_download_button.clicked.connect(lambda: self.download_requested.emit("planetary_ephemeris"))
        note_row.addWidget(self.ephemeris_note, 1)
        note_row.addWidget(self.ephemeris_download_button)
        self._ephemeris_note_row = QWidget()
        self._ephemeris_note_row.setLayout(note_row)
        note_row.setContentsMargins(0, 0, 0, 0)
        form.addRow("", self._ephemeris_note_row)
        self.refresh_ephemeris_note()

        self._on_central_body_changed(gravity.central_body)  # applies the gravity-field gate immediately
        return group

    def refresh_ephemeris_note(self, *_args) -> None:
        """The note under Ephemeris: shown while DE440 is chosen and not installed."""
        from ..engine import ephemerides

        name = self.ephemeris_combo.currentData()
        missing = name != ephemerides.DEFAULT and ephemerides.installed(name) is None
        self._ephemeris_note_row.setVisible(missing)
        if missing:
            self.ephemeris_note.setText(f"{name} is not installed on this computer: a run stops until it is. "
                                        "Download it here or in Reference data, or import a copy there.")

    def central_body(self) -> str:
        """The central body chosen, as the scenario file writes it ("mars barycenter")."""
        return self.central_body_combo.currentData()

    def _on_central_body_changed(self, text: str) -> None:
        self._refresh_third_body_choices()
        field = GRAVITY_FIELDS.get(text)
        # Spherical harmonics needs a gravity-field file for the central
        # body (GRAVITY_FIELDS); the schema
        # refuses any other body with central_body_degree > 0. Disabling it
        # here means the GUI can never construct that invalid combination,
        # rather than letting the user discover it only when a run fails.
        no_field = f"Off: spherical-harmonics gravity needs a gravity field: {_FIELD_BODIES}. " \
                   "Choose one of them as the central body to turn it on."
        if field is None:
            self.enable_harmonics_check.setChecked(False)
            own_tooltip(self.enable_harmonics_check, "")
        else:
            self.central_body_degree_spin.setRange(0, field[1])
            own_tooltip(self.enable_harmonics_check, (
                f"Checking this ON replaces the idealized point-mass gravity model with the central body's "
                f"real, lumpy mass distribution (the {field[0]} gravity field, up to degree {field[1]}) – this "
                "is what makes effects like J2 nodal/apsidal precession real rather than absent, and is "
                "REQUIRED for a genuine Sun-synchronous orbit to actually stay Sun-synchronous over time. "
                "Point-mass gravity alone (this unchecked) has no such precession at all."))
        # Off with the reason and what turns it on, in the tooltip (UI audit UI-42).
        set_off_reason(self.enable_harmonics_check, field is not None, no_field)
        self._show_degree()
        is_small_body = text in SMALL_BODY_CENTRAL_BODIES
        if not is_small_body:
            self.polyhedral_gravity_check.setChecked(False)
        set_off_reason(self.polyhedral_gravity_check, is_small_body,
                       "Off: gravity from a shape model is for a small body. Choose 433 Eros as the central body "
                       "to turn it on.")
        has_albedo_map = text in ALBEDO_MAPS
        if not has_albedo_map:
            self.albedo_check.setChecked(False)
        set_off_reason(self.albedo_check, has_albedo_map,
                       "Off: the central body has no albedo map. Choose Earth or Mars as the central body to turn "
                       "it on.")

    def _show_degree(self) -> None:
        """Degree/order: on with spherical-harmonics gravity, else off with the reason."""
        if not self.enable_harmonics_check.isEnabledTo(self):
            reason = (f"Off: spherical-harmonics gravity needs a gravity field: {_FIELD_BODIES}. "
                      "Choose one of them as the central body, then tick Enable spherical-harmonics gravity.")
        else:
            reason = "Off: the central body is a point mass. Tick Enable spherical-harmonics gravity to set it."
        for spin in (self.central_body_degree_spin, self.central_body_order_spin):
            set_off_reason(spin, self.enable_harmonics_check.isEnabledTo(self)
                           and self.enable_harmonics_check.isChecked(), reason)

    def _on_harmonics_toggled(self, checked: bool) -> None:
        self._show_degree()
        if checked and self.central_body_degree_spin.value() == 0:
            self.central_body_degree_spin.setValue(_DEFAULT_HARMONICS_DEGREE)

    def _refresh_third_body_choices(self, checked: list | None = None) -> None:
        checked = set(checked) if checked is not None else self._checked_third_bodies()
        central = self.central_body()
        self.third_body_list.blockSignals(True)
        self.third_body_list.clear()
        for body in SUPPORTED_CENTRAL_BODIES:
            if body == central:
                continue
            item = QListWidgetItem(body_label(body))  # its label shown, its code kept (UI-08)
            item.setData(Qt.ItemDataRole.UserRole, body)
            item.setToolTip(body)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if body in checked else Qt.CheckState.Unchecked)
            self.third_body_list.addItem(item)
        rows = self.third_body_list.count()
        self.third_body_list.setFixedHeight(rows * max(ROW_HEIGHT, self.third_body_list.sizeHintForRow(0))
                                            + 2 * self.third_body_list.frameWidth())
        self.third_body_list.blockSignals(False)

    def _checked_third_bodies(self) -> list:
        result = []
        for i in range(self.third_body_list.count()):
            item = self.third_body_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                result.append(item.data(Qt.ItemDataRole.UserRole))
        return result

    def _build_sim_settings_group(self, sim_settings: SimSettings) -> QGroupBox:
        group = QGroupBox("Simulation settings")
        form = QFormLayout(group)

        self.duration_days_spin = PreciseDoubleSpinBox()
        self.duration_days_spin.setRange(0.0001, SimSettings._MAX_DURATION_DAYS)
        self.duration_days_spin.setDecimals(4)
        self.duration_days_spin.setValue(sim_settings.duration_days)
        self.duration_days_spin.setToolTip(
            "Total simulated time, starting from the epoch. Longer means more wall-clock run "
            "time (roughly proportional to duration / task rate below) and a bigger recorded "
            "dataset – pick just enough to see what you're looking for (e.g. a few orbits for "
            "a quick geometry check, weeks/months for a real decay/station-keeping study). "
            "Over 100 days runs as several shorter simulations, chained."
        )
        form.addRow("Duration [days]", self.duration_days_spin)
        # With a Mission Sequence its steps decide how long the run is (audit G4).
        self.duration_note = QLabel("")
        self.duration_note.setWordWrap(True)
        set_role(self.duration_note, tone="secondary")
        self.duration_note.hide()
        form.addRow("", self.duration_note)

        self.task_rate_spin = PreciseDoubleSpinBox()
        self.task_rate_spin.setRange(0.001, 1.0e6)
        self.task_rate_spin.setDecimals(3)
        self.task_rate_spin.setValue(sim_settings.dynamics_task_rate_s)
        self.task_rate_spin.setToolTip(
            "How often the dynamics are integrated and recorded – the real numerical time "
            "step. Smaller = finer resolution and better numerical accuracy, but more compute "
            "(more steps for the same duration). A fast-moving/rotating spacecraft (active "
            "attitude control, a fast orbit) typically needs a smaller rate than a slow, "
            "coasting one to stay both accurate and stable."
        )
        form.addRow("Dynamics task rate [s]", self.task_rate_spin)

        self.record_interval_spin = PreciseDoubleSpinBox()
        self.record_interval_spin.setRange(0.0, 86400.0)
        self.record_interval_spin.setDecimals(1)
        self.record_interval_spin.setSingleStep(60.0)
        self.record_interval_spin.setSpecialValueText("Every step")
        self.record_interval_spin.setValue(sim_settings.record_interval_s)
        self.record_interval_spin.setToolTip(
            "How often results are recorded. Long runs need this: a year at a 30 s step is a million "
            "samples per plot. Burns still show however short; passes shorter than this may not."
        )
        form.addRow("Record every [s]", self.record_interval_spin)
        # Recorded on dynamics steps only: the interval is rounded up to whole steps (audit SIM-10).
        self.record_note = QLabel("")
        self.record_note.setWordWrap(True)
        set_role(self.record_note, tone="caution")
        self.record_note.hide()
        form.addRow("", self.record_note)

        # The rates of the environment and of the attitude flight software (slice TR-R4-08): empty (shown
        # as "Every step") runs them at every dynamics step, in the dynamics task (decision TRATE-1).
        self.environment_rate_spin = PreciseDoubleSpinBox()
        self.fsw_rate_spin = PreciseDoubleSpinBox()
        for spin, value in ((self.environment_rate_spin, sim_settings.environment_task_rate_s),
                            (self.fsw_rate_spin, sim_settings.fsw_task_rate_s)):
            spin.setRange(0.0, 86400.0)
            spin.setDecimals(3)
            spin.setSingleStep(10.0)
            spin.setSpecialValueText("Every step")
            spin.setValue(value or 0.0)
        self.environment_rate_spin.setToolTip(
            "How often the eclipse, the atmosphere, the space weather, the wind, the magnetic field and the "
            "albedo are worked out: a whole number of dynamics steps. In between they keep their last value, "
            "so a run is faster and an eclipse edge or a density change shows later. Every step is the default.")
        self.fsw_rate_spin.setToolTip(
            "How often the attitude flight software runs (guidance, the controller, the wheel and thruster "
            "commands, momentum management, the Sun estimator): a whole number of dynamics steps. The "
            "actuators keep its last command in between, as on a real computer. Every step is the default.")
        form.addRow("Environment every [s]", self.environment_rate_spin)
        form.addRow("Flight software every [s]", self.fsw_rate_spin)
        self.task_rate_note = QLabel("")
        self.task_rate_note.setWordWrap(True)
        set_role(self.task_rate_note, tone="caution")
        self.task_rate_note.hide()
        form.addRow("", self.task_rate_note)

        self.integrator_combo = ComboBox()
        self.integrator_combo.addItems(SUPPORTED_INTEGRATORS)
        self.integrator_combo.setCurrentText(sim_settings.integrator)
        self.integrator_combo.setToolTip(
            "The numerical method used to step the dynamics forward in time. 'euler'/'rk2' are "
            "simple, lower-order fixed-step methods: a one-day LEO orbit was 130 km off with rk2 at a "
            "10 s step and 1 km at 1 s, and thousands of km off with euler at any step. 'rkf45'/'rkf78' "
            "are higher-order Runge-Kutta-Fehlberg methods – accurate to centimetres at 10 s, the right "
            "choice for an orbit (rkf78 is this app's own default). 'dp87' (Prince-Dormand 8(7), orbit-only "
            "runs) keeps the orbit at a 300 s step, for runs of months to years: thirty days in a 700 km "
            "orbit were 380 m off at 300 s, and 8.6 m with rkf78 at 60 s. A run with thrusters uses rkf45 "
            "when rkf78 is chosen: rkf78 gives a pulse shorter than a step the wrong strength."
        )
        form.addRow("Integrator", self.integrator_combo)
        # The fixed-step integrators' accuracy at this step (audit SIM-01), as in Problems.
        self.integrator_note = QLabel("")
        self.integrator_note.setWordWrap(True)
        set_role(self.integrator_note, tone="caution")
        self.integrator_note.hide()
        form.addRow("", self.integrator_note)

        # The adaptive integrators' error tolerances (slice TR-R4-01): parameters of the project
        # configuration (config.parameters dynamics.*), shown with the value in effect and written into the
        # configuration file the scenario names, as Scenario › Assumptions writes it.
        self._configuration = None  # gui.assumptions_page.AssumptionsPage: file_path() and overrides()
        self.relative_tolerance_edit = QLineEdit()
        self.absolute_tolerance_edit = QLineEdit()
        for edit, which in ((self.relative_tolerance_edit, 0), (self.absolute_tolerance_edit, 1)):
            validator = QDoubleValidator(1e-14, 1e-2, 20, edit)  # [-] the widest bounds of the four parameters
            validator.setNotation(QDoubleValidator.Notation.ScientificNotation)
            edit.setValidator(validator)
            edit.editingFinished.connect(lambda w=which: self._on_tolerance_edited(w))
        form.addRow("Relative tolerance", self.relative_tolerance_edit)
        form.addRow("Absolute tolerance", self.absolute_tolerance_edit)
        self.tolerance_note = QLabel("")
        self.tolerance_note.setWordWrap(True)
        set_role(self.tolerance_note, tone="secondary")
        form.addRow("", self.tolerance_note)
        self.integrator_combo.currentTextChanged.connect(self._show_tolerances)
        self._show_tolerances()

        self.seed_spin = SpinBox()
        self.seed_spin.setRange(0, 2 ** 31 - 1)
        self.seed_spin.setValue(sim_settings.seed)
        self.seed_spin.setToolTip(
            "Each sensor's noise, the navigation error and random faults draw from their own seed, "
            "derived from this one: the same seed gives the same run; another gives another "
            "realisation of the noise."
        )
        form.addRow("Random seed", self.seed_spin)

        for signal in (self.task_rate_spin.valueChanged, self.record_interval_spin.valueChanged,
                       self.integrator_combo.currentTextChanged, self.environment_rate_spin.valueChanged,
                       self.fsw_rate_spin.valueChanged):
            signal.connect(self._update_step_notes)
        self._update_step_notes()
        return group

    def set_configuration(self, configuration) -> None:
        """Where the tolerances are read and written: ``configuration`` (the
        Assumptions page) gives ``file_path()`` (the project configuration
        file, or None) and ``overrides()`` (the values it sets)."""
        self._configuration = configuration
        self._show_tolerances()
        self.shadowing_field.set_source(configuration)

    def tolerance_parameters(self) -> tuple[str, str] | None:
        """The registry names of the chosen integrator's (relative, absolute)
        tolerances, or None for a fixed-step integrator."""
        names = INTEGRATOR_TOLERANCE_PARAMETERS.get(self.integrator_combo.currentText())
        return None if names is None else (f"dynamics.{names[0]}", f"dynamics.{names[1]}")

    def _show_tolerances(self, *_args) -> None:
        """The tolerances in effect for the chosen integrator; editable when
        the scenario names a configuration file."""
        names = self.tolerance_parameters()
        edits = (self.relative_tolerance_edit, self.absolute_tolerance_edit)
        path = self._configuration.file_path() if self._configuration is not None else None
        overrides = self._configuration.overrides() if self._configuration is not None else {}
        if names is None:
            for edit in edits:
                edit.setText("")
                set_off_reason(edit, False, _FIXED_STEP.format(integrator=self.integrator_combo.currentText()))
            self.tolerance_note.setText("")
            self.tolerance_note.hide()
            return
        for edit, name in zip(edits, names):
            edit.setText(files.format_value(registry.effective(name, overrides)))
            own_tooltip(edit, f"{registry.parameter(name).controls} Parameter {name}.")
            set_off_reason(edit, path is not None, _NO_CONFIGURATION)
        changed = [name for name in names if name in overrides]
        self.tolerance_note.setText(
            f"Set in {path.name}." if changed and path is not None else
            "The defaults; a value set here goes into the project configuration file." if path is not None else
            "The defaults. Name a configuration file on Scenario › Assumptions to change them.")
        self.tolerance_note.show()

    def _on_tolerance_edited(self, which: int) -> None:
        """Writes the typed tolerance into the configuration file; a value the
        parameter refuses puts the one in effect back, with the reason."""
        names = self.tolerance_parameters()
        path = self._configuration.file_path() if self._configuration is not None else None
        if names is None or path is None:
            return
        edit = (self.relative_tolerance_edit, self.absolute_tolerance_edit)[which]
        name = names[which]
        overrides = self._configuration.overrides()
        try:
            value = float(edit.text())
        except ValueError:
            self._show_tolerances()
            return
        if value == registry.effective(name, overrides):
            return
        try:
            files.set_value(path, name, value)
        except ConfigError as exc:
            self._show_tolerances()
            self.tolerance_note.setText(_sentence(str(exc)))
            return
        self.configuration_edited.emit()  # the Assumptions page reads the file again, then set_configuration

    def _build_force_model_group(self) -> QGroupBox:
        """The force model (slice TR-R4-03): each force per spacecraft with its
        model and a Go to the field that sets it, and what the run does not
        model. Filled by :meth:`set_force_model`."""
        group = QGroupBox("Force model")
        layout = QVBoxLayout(group)
        self.force_table = ValueTable("", [*FORCE_HEADERS, ""])  # the last column: each row's Go to
        layout.addWidget(self.force_table)
        self._force_paths: list[str] = []
        self.force_go_buttons: list[QPushButton] = []
        self.not_modelled_label = set_role(QLabel("Not modelled"), role="caption")
        layout.addWidget(self.not_modelled_label)
        self.not_modelled_list = NoteList("note", [])
        layout.addWidget(self.not_modelled_list)
        self.force_model_empty = QLabel("Shown once the scenario can be read.")
        set_role(self.force_model_empty, tone="secondary")
        layout.addWidget(self.force_model_empty)
        self.force_table.hide()
        self.not_modelled_label.hide()
        self.not_modelled_list.hide()
        return group

    def set_force_model(self, terms, not_modelled: list[str]) -> None:
        """``terms``: ``engine.scenario_explainer.ForceTerm`` list (None: the
        scenario cannot be read now); ``not_modelled``: one line each."""
        has_terms = terms is not None
        self.force_model_empty.setVisible(not has_terms)
        self.force_table.setVisible(has_terms)
        self.not_modelled_label.setVisible(has_terms and bool(not_modelled))
        self.not_modelled_list.setVisible(has_terms and bool(not_modelled))
        if not has_terms:
            return
        self._force_paths = [term.path for term in terms]
        self.force_table.set_rows([term.row() for term in terms])
        self.force_table.wrap_column(2)  # the model: never wider than the page
        self.force_go_buttons = []
        for row, term in enumerate(terms):
            button = set_role(QPushButton("Go to"), variant="ghost")
            button.setToolTip(f"Show the field that sets it ({term.path})")
            button.setAccessibleName(f"Go to {term.force} of {term.spacecraft}")
            button.clicked.connect(lambda _checked=False, r=row: self.request_force_field(r))
            self.force_table.grid.addWidget(button, row + 1, len(FORCE_HEADERS))
            self.force_go_buttons.append(button)
        self.not_modelled_list.set_notes(list(not_modelled))

    def force_rows(self) -> list[list[str]]:
        """The force model's rows as shown (for tests and the Explain match)."""
        return self.force_table.rows

    def request_force_field(self, row: int) -> None:
        """Go to the field of force ``row`` (its Go to)."""
        if 0 <= row < len(self._force_paths):
            self.field_requested.emit(self._force_paths[row])

    def _update_step_notes(self, *_args) -> None:
        """Under the integrator and 'Record every': the warnings Problems
        gives for them (scenario_checks.integrator_warnings,
        recording_rounded_warnings), as the fields are edited."""
        settings = self.to_sim_settings()
        for label, warnings in ((self.integrator_note, scenario_checks.integrator_warnings(settings)),
                                (self.record_note, scenario_checks.recording_rounded_warnings(settings))):
            label.setVisible(bool(warnings))
            label.setText(_sentence(warnings[0]) if warnings else "")
        # A rate must be a whole number of dynamics steps (decision TRATE-1): said here, as the fields
        # are edited, before OK refuses it.
        step_ns = max(1, round(settings.dynamics_task_rate_s * 1e9))  # [ns]
        wrong = [title for title, rate in (("environment", settings.environment_task_rate_s),
                                           ("flight software", settings.fsw_task_rate_s))
                 if rate is not None and (round(rate * 1e9) < step_ns or round(rate * 1e9) % step_ns)]
        self.task_rate_note.setVisible(bool(wrong))
        self.task_rate_note.setText(
            f"The {' and '.join(wrong)} rate must be a whole number of dynamics steps "
            f"({settings.dynamics_task_rate_s:g} s, {2 * settings.dynamics_task_rate_s:g} s, ...)." if wrong else "")

    def _build_space_weather_group(self, space_weather: SpaceWeatherConfig) -> QGroupBox:
        # "&&", not "&": Qt treats a single "&" in a QGroupBox title as a
        # mnemonic marker (it consumes the "&" and underlines the next
        # character instead of showing it) -- confirmed by actually
        # rendering this dialog and looking at the PNG, where the plain
        # "&" version rendered as a visibly broken "Atmosphere _drag".
        # "&&" is Qt's own documented escape for a literal "&" character.
        group = QGroupBox("Atmosphere && drag")
        group_layout = QVBoxLayout(group)

        # Real user report: looked for solar radiation pressure in THIS
        # dialog, didn't find it, read that as "not supported" -- it's a
        # per-spacecraft field (needs that spacecraft's own cross-section/
        # coefficient either way), on SpacecraftEditorDialog's "Orbit /
        # mass" tab instead. See this module's own docstring for the full
        # reasoning on why it stays there rather than moving here.
        #
        # Added via group_layout.addWidget(), NOT form.addRow(): a real
        # rendering bug, found by actually looking at this dialog (not
        # just reading the code) -- QFormLayout.addRow() given a single
        # spanning widget did not reserve this label its full wrapped
        # height (confirmed directly: geometry().height() was 27px while
        # the label's own heightForWidth(520) said it needed 68px), so
        # two of its three lines were silently clipped off. A plain
        # QVBoxLayout.addWidget(), the same mechanism this dialog's own
        # top-level intro_label already uses successfully, doesn't have
        # that negotiation problem.
        srp_pointer = QLabel(
            "Drag and solar radiation pressure are set per spacecraft, in its Mass and drag section."
        )
        srp_pointer.setWordWrap(True)
        srp_pointer.setMaximumWidth(_CONTENT_WIDTH)
        group_layout.addWidget(srp_pointer)

        form = QFormLayout()
        group_layout.addLayout(form)

        self.atmosphere_model_combo = ComboBox()
        # (display text, schema value): SpaceWeatherConfig.atmosphere_model's docstring.
        self._atmosphere_model_items = [("NRLMSISE-00 (real space weather)", "nrlmsise00"),
                                         ("Exponential (simple, no space weather)", "exponential"),
                                         ("Tabular (a published profile, no space weather)", "tabular"),
                                         ("Jacchia-Roberts (GMAT's, real space weather)", "jacchia_roberts"),
                                         ("Constant (one density everywhere)", "constant")]
        for label, _value in self._atmosphere_model_items:
            self.atmosphere_model_combo.addItem(label)
        self.atmosphere_model_combo.setCurrentIndex(
            [value for _label, value in self._atmosphere_model_items].index(space_weather.atmosphere_model)
            if space_weather.atmosphere_model in ATMOSPHERE_MODELS else 0
        )
        self.atmosphere_model_combo.setToolTip(
            "What atmospheric density model drag (see each spacecraft's own 'Enable "
            "atmospheric drag' checkbox) is actually computed from. NRLMSISE-00 is a real, "
            "physically-detailed density model that responds to solar/geomagnetic activity "
            "(set via Source/Solar activity below); Jacchia-Roberts (GMAT's model) reads the same "
            "space weather; Exponential is a much simpler fallback with "
            "no space-weather dependence at all – only use it when you specifically want to "
            "isolate drag's effect from solar-cycle variability."
        )
        self.atmosphere_model_combo.currentIndexChanged.connect(self._on_atmosphere_model_changed)
        form.addRow("Atmosphere model", self.atmosphere_model_combo)

        self.atmosphere_table_combo = ComboBox()
        self._atmosphere_table_items = list(ATMOSPHERE_TABLES)
        for name in self._atmosphere_table_items:
            if name == atmosphere_tables.USER:  # a table of your own (decision AT-1)
                self.atmosphere_table_combo.addItem("Your own table (a file)")
                self.atmosphere_table_combo.setItemData(
                    self.atmosphere_table_combo.count() - 1,
                    "A CSV or text file: altitude [km], density [kg/m^3] and optionally temperature [K] per row.",
                    Qt.ItemDataRole.ToolTipRole)
                continue
            table = atmosphere_tables.table(name)
            self.atmosphere_table_combo.addItem(f"{table.title} ({table.bottom_km:g} to {table.top_km:g} km)")
            self.atmosphere_table_combo.setItemData(self.atmosphere_table_combo.count() - 1,
                                                    f"{table.source} Made for: {table.conditions}",
                                                    Qt.ItemDataRole.ToolTipRole)
        self.atmosphere_table_combo.setCurrentIndex(
            self._atmosphere_table_items.index(space_weather.atmosphere_table)
            if space_weather.atmosphere_table in self._atmosphere_table_items else 0)
        self.atmosphere_table_combo.setToolTip(
            "The profile the tabular model interpolates: density by altitude only, the same everywhere and at "
            "every time, and 0 above its top. Basilisk ships these tables; hover an item for its source.")
        self.atmosphere_table_combo.currentIndexChanged.connect(self._on_atmosphere_table_changed)
        form.addRow("Atmosphere table", self.atmosphere_table_combo)

        table_file_row = QHBoxLayout()
        self.atmosphere_table_file_edit = QLineEdit(space_weather.atmosphere_table_file or "")
        self.atmosphere_table_file_edit.setPlaceholderText("only used with Your own table")
        self.atmosphere_table_file_edit.setToolTip(
            "Your atmosphere table: a CSV or text file with one row per altitude: the altitude [km], the "
            "density [kg/m^3] and optionally the temperature [K]. Altitudes rise from row to row; a header line "
            "and lines starting with # are skipped. Drag is 0 outside the table. A relative path is read from "
            "the scenario file's folder.")
        self.atmosphere_table_file_browse_button = QPushButton("Browse...")
        self.atmosphere_table_file_browse_button.clicked.connect(self._on_browse_atmosphere_table_file)
        table_file_row.addWidget(self.atmosphere_table_file_edit)
        table_file_row.addWidget(self.atmosphere_table_file_browse_button)
        form.addRow("Table file", table_file_row)

        # The constant atmosphere's density (decision AT-2): 0 leaves it unset.
        self.constant_density_spin = NumberField("kg/m^3", 0.0, MAX_CONSTANT_DENSITY_KG_M3, decimals=0,
                                                 value=space_weather.constant_density_kg_m3 or 0.0)
        self.constant_density_spin.setToolTip(
            "The density the constant atmosphere gives at every altitude and time [kg/m^3], e.g. 1e-12 near "
            "400 km. For checks and teaching: drag with no altitude or solar dependence.")
        form.addRow("Constant density", self.constant_density_spin)

        # Display labels; the scenario file keeps "bundled" and "local_file" (audit 2026-12 UX-15).
        self.space_weather_source_combo = ComboBox()
        for source in SUPPORTED_SPACE_WEATHER_SOURCES:
            self.space_weather_source_combo.addItem(SPACE_WEATHER_SOURCE_LABELS.get(source, source), source)
        self.space_weather_source_combo.setCurrentIndex(
            max(self.space_weather_source_combo.findData(space_weather.source), 0))
        self.space_weather_source_combo.setToolTip(
            f"Where NRLMSISE-00's observed F10.7 and Ap come from – real data only. "
            f"{SPACE_WEATHER_SOURCE_LABELS['bundled']}: CelesTrak's record shipped with the app (since 1957, plus a "
            f"45-day forecast); a newer copy from the startup download is used automatically. "
            f"{SPACE_WEATHER_SOURCE_LABELS['local_file']}: a CelesTrak file of yours. Later days use NASA MSFC's "
            f"prediction (below)."
        )
        self.space_weather_source_combo.currentIndexChanged.connect(self._on_space_weather_source_index)
        form.addRow("Source", self.space_weather_source_combo)

        local_file_row = QHBoxLayout()
        self.local_file_edit = QLineEdit(space_weather.local_file_path or "")
        self.local_file_edit.setToolTip(
            "A CelesTrak space-weather file (SW-All.txt or .csv) you downloaded yourself – "
            f"only read when Source above is {SPACE_WEATHER_SOURCE_LABELS['local_file']}. This app never fetches it "
            "at run time."
        )
        self.local_file_edit.setPlaceholderText(f"only used when Source is {SPACE_WEATHER_SOURCE_LABELS['local_file']}")
        self.local_file_browse_button = QPushButton("Browse...")
        self.local_file_browse_button.clicked.connect(self._on_browse_local_file)
        local_file_row.addWidget(self.local_file_edit)
        local_file_row.addWidget(self.local_file_browse_button)
        form.addRow("Local file", local_file_row)

        # The field's tooltip names MSFC: the entries leave it out, so the longest fits the field whole
        # (audit 2026-12 VC-12: "Nominal: MSFC 50th percentile (AD10 end of life)" ended in "…").
        self._forecast_items = [("Nominal: 50th percentile (AD10 end of life)", 50.0),
                                ("Conservative: 95th percentile (AD10 operations)", 95.0),
                                ("Low: 5th percentile", 5.0)]
        self.forecast_percentile_combo = ComboBox()
        for label, _value in self._forecast_items:
            self.forecast_percentile_combo.addItem(label)
        self.forecast_percentile_combo.setCurrentIndex(
            next((i for i, (_l, v) in enumerate(self._forecast_items) if v == float(space_weather.forecast_percentile)),
                 0))
        self.forecast_percentile_combo.setToolTip(
            "Solar activity past the observations: NASA MSFC's predicted solar cycle (F10.7 and Ap) at "
            "this percentile. ESA AD10 (EOP-FM/2024-07-177) Sec. 5.9: 95th for operations budgets, "
            "50th for end of life. Observed days always use the observations."
        )
        form.addRow("Solar activity", self.forecast_percentile_combo)

        msfc_row = QHBoxLayout()
        self.msfc_file_edit = QLineEdit(space_weather.msfc_file_path or "")
        self.msfc_file_edit.setPlaceholderText("(MSFC prediction shipped with the app)")
        self.msfc_file_edit.setToolTip(
            "Your own NASA MSFC prediction table (e.g. dec2026f10-prd.txt), to keep a study on the "
            "file it started with. Empty: the one shipped with the app."
        )
        self.msfc_browse_button = QPushButton("Browse...")
        self.msfc_browse_button.clicked.connect(self._on_browse_msfc_file)
        msfc_row.addWidget(self.msfc_file_edit)
        msfc_row.addWidget(self.msfc_browse_button)
        form.addRow("MSFC prediction", msfc_row)

        # cache_dir: internal-infra override, not a mission-design knob --
        # see SpaceWeatherConfig.cache_dir's own comment. Blank (the
        # common case) keeps the None default, which lets
        # engine.spaceweather pick its own cache directory. Rarely
        # needed; included here only so a value already set on a
        # hand-edited scenario round-trips instead of being silently
        # dropped on save (same reasoning as every other optional field
        # in this dialog).
        self.cache_dir_edit = QLineEdit(space_weather.cache_dir or "")
        self.cache_dir_edit.setPlaceholderText("(default cache directory)")
        self.cache_dir_edit.setToolTip(
            "Overrides where engine.spaceweather caches fetched space-weather data on disk. "
            "Rarely needed – leave blank unless you specifically need a non-default cache "
            "location (e.g. a read-only home directory)."
        )
        form.addRow("Cache directory (advanced)", self.cache_dir_edit)

        # The file the run will read, beside the source (FA-12): shown once the Environment page gives the
        # epoch (ScenarioEditorWidget), found again 250 ms after a change, in a worker.
        self.space_weather_file = SpaceWeatherFileView()
        group_layout.addWidget(self.space_weather_file)
        for signal in (self.space_weather_source_combo.currentIndexChanged, self.local_file_edit.textChanged,
                       self.forecast_percentile_combo.currentIndexChanged, self.msfc_file_edit.textChanged,
                       self.cache_dir_edit.textChanged, self.atmosphere_model_combo.currentIndexChanged):
            signal.connect(self.space_weather_file.refresh)

        self._on_atmosphere_model_changed(self.atmosphere_model_combo.currentIndex())
        self._on_space_weather_source_changed(self._space_weather_source())
        return group

    def _on_atmosphere_model_changed(self, _index: int) -> None:
        is_msis = self._selected_atmosphere_model() in SPACE_WEATHER_ATMOSPHERE_MODELS
        # Exponential ignores source/local_file_path/solar activity entirely
        # (schema.scenario.SpaceWeatherConfig's own docstring) -- greyed
        # out rather than hidden, so switching back doesn't lose whatever
        # the user had set.
        # Off with the reason and what turns it on, in the tooltip (UI audit UI-42).
        for widget in (self.space_weather_source_combo, self.forecast_percentile_combo, self.msfc_file_edit,
                       self.msfc_browse_button):
            set_off_reason(widget, is_msis, _NOT_MSIS)
        self._show_local_file(self._space_weather_source())
        set_off_reason(self.atmosphere_table_combo, self._selected_atmosphere_model() == "tabular",
                       "Off: the atmosphere model is not the tabular one. Choose Tabular as the Atmosphere model "
                       "to pick a table.")
        set_off_reason(self.constant_density_spin, self._selected_atmosphere_model() == "constant",
                       "Off: the atmosphere model is not the constant one. Choose Constant as the Atmosphere model "
                       "to give a density.")
        self._on_atmosphere_table_changed(self.atmosphere_table_combo.currentIndex())

    def _selected_atmosphere_table(self) -> str:
        return self._atmosphere_table_items[self.atmosphere_table_combo.currentIndex()]

    def _on_atmosphere_table_changed(self, _index: int) -> None:
        """The table file and its Browse...: on for the tabular model with Your own table."""
        tabular = self._selected_atmosphere_model() == "tabular"
        reason = ("Off: the atmosphere model is not the tabular one. Choose Tabular as the Atmosphere model and "
                  "Your own table as the Atmosphere table to give a file." if not tabular else
                  "Off: the Atmosphere table is a published one. Choose Your own table to give a file.")
        for widget in (self.atmosphere_table_file_edit, self.atmosphere_table_file_browse_button):
            set_off_reason(widget, tabular and self._selected_atmosphere_table() == atmosphere_tables.USER, reason)

    def _show_local_file(self, source: str) -> None:
        """The local file and its Browse...: on for a space-weather model with the local_file source."""
        is_msis = self._selected_atmosphere_model() in SPACE_WEATHER_ATMOSPHERE_MODELS
        reason = _NOT_MSIS if not is_msis else (f"Off: the space weather comes from the Source chosen. Choose "
                                                f"{SPACE_WEATHER_SOURCE_LABELS['local_file']} as the Source to give "
                                                f"a file.")
        for widget in (self.local_file_edit, self.local_file_browse_button):
            set_off_reason(widget, is_msis and source == "local_file", reason)

    def _space_weather_source(self) -> str:
        """The Source chosen, as the scenario file names it ("bundled" or "local_file")."""
        return self.space_weather_source_combo.currentData() or SUPPORTED_SPACE_WEATHER_SOURCES[0]

    def _selected_atmosphere_model(self) -> str:
        return self._atmosphere_model_items[self.atmosphere_model_combo.currentIndex()][1]

    def _on_space_weather_source_index(self, _index: int) -> None:
        self._on_space_weather_source_changed(self._space_weather_source())

    def _on_space_weather_source_changed(self, source: str) -> None:
        self._show_local_file(source)
        if source == "local_file":
            self._suggest_cached_local_file()

    def _suggest_cached_local_file(self) -> None:
        """Fill an empty "Local CSV file" with the most recently
        startup-fetched CelesTrak CSV (see gui.startup_fetch_dialog), so a
        fetched file is usable without knowing where it went. Only when
        the source IS local_file: real bug, found on a real user's
        machine, where pre-filling it for every scenario meant merely
        opening this dialog and clicking OK wrote the user's own absolute
        cache path into a bundled-source scenario (and so into any file
        they saved and shared). Never touches the network -- it only
        checks whether a previous fetch already left a file on disk.
        """
        if self.local_file_edit.text().strip():
            return
        from ..engine import spaceweather as sw
        cached = sw.cached_fetch_path()
        if cached is not None:
            self.local_file_edit.setText(str(cached))

    def _on_browse_msfc_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Select an MSFC prediction table", "", "Text (*.txt)")
        if path:
            self.msfc_file_edit.setText(path)

    def _on_browse_atmosphere_table_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Select an atmosphere table", "",
                                                    "Tables (*.csv *.txt *.dat);;All files (*)")
        if path:
            self.atmosphere_table_file_edit.setText(path)

    def _on_browse_local_file(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(self, "Select a CelesTrak space-weather file", "",
                                                    "Space weather (*.txt *.csv)")
        if path:
            self.local_file_edit.setText(path)

    # -- (dis)assembly -------------------------------------------------------
    def to_gravity(self) -> GravityConfig:
        return GravityConfig(
            central_body=self.central_body(),
            central_body_degree=(
                self.central_body_degree_spin.value() if self.enable_harmonics_check.isChecked() else 0
            ),
            central_body_order=(
                self.central_body_order_spin.value()
                if self.enable_harmonics_check.isChecked() and self.central_body_order_spin.value() >= 0 else None
            ),
            third_body_perturbers=self._checked_third_bodies(),
            polyhedral_gravity=self.polyhedral_gravity_check.isChecked(),
            albedo=self.albedo_check.isChecked(),
        )

    def set_sequence_length(self, text: str | None) -> None:
        """Under Duration, with a Mission Sequence: that its steps decide how
        long the run is (``text``, e.g. "58 min + 2 event or condition
        stops"), and what the Duration still sets. None hides it."""
        self.duration_note.setVisible(text is not None)
        if text is not None:
            self.duration_note.setText(
                f"The Mission Sequence decides how long the run is: {text}. The Duration must still cover it: "
                "the space weather for drag is loaded for the Duration and 10 days after it.")

    def to_sim_settings(self) -> SimSettings:
        return SimSettings(
            duration_days=self.duration_days_spin.value(),
            dynamics_task_rate_s=self.task_rate_spin.value(),
            integrator=self.integrator_combo.currentText(),
            record_interval_s=self.record_interval_spin.value(),
            seed=self.seed_spin.value(),
            environment_task_rate_s=self.environment_rate_spin.value() or None,
            fsw_task_rate_s=self.fsw_rate_spin.value() or None,
            ephemeris=self.ephemeris_combo.currentData() or EPHEMERIDES[0],
        )

    def to_space_weather(self) -> SpaceWeatherConfig:
        return SpaceWeatherConfig(
            source=self._space_weather_source(),
            local_file_path=self.local_file_edit.text().strip() or None,
            cache_dir=self.cache_dir_edit.text().strip() or None,
            atmosphere_model=self._selected_atmosphere_model(),
            atmosphere_table=self._selected_atmosphere_table(),
            atmosphere_table_file=self.atmosphere_table_file_edit.text().strip() or None,
            constant_density_kg_m3=self.constant_density_spin.value() or None,
            forecast_percentile=self._forecast_items[self.forecast_percentile_combo.currentIndex()][1],
            msfc_file_path=self.msfc_file_edit.text().strip() or None,
        )

    def _on_accept(self) -> None:
        try:
            self.to_gravity().validate()
            self.to_sim_settings().validate()
            self.to_space_weather().validate()
        except ScenarioValidationError as exc:
            location = locate(str(exc))
            self.show_problem(location.path if location is not None and location.area == PROPAGATION else "",
                              str(exc))
            return
        self.accept()

    # Where a propagation field's widget is (docs/ux-audit.md U-12).
    _FIELD_WIDGETS = {"gravity.central_body": "central_body_combo",
                      "gravity.central_body_degree": "central_body_degree_spin",
                      "gravity.central_body_order": "central_body_order_spin",
                      "gravity.third_body_perturbers": "third_body_list",
                      "sim_settings.duration_days": "duration_days_spin",
                      "sim_settings.dynamics_task_rate_s": "task_rate_spin",
                      "sim_settings.record_interval_s": "record_interval_spin",
                      "sim_settings.environment_task_rate_s": "environment_rate_spin",
                      "sim_settings.fsw_task_rate_s": "fsw_rate_spin",
                      "sim_settings.integrator": "integrator_combo",
                      "sim_settings.seed": "seed_spin",
                      "sim_settings.ephemeris": "ephemeris_combo",
                      "space_weather.source": "space_weather_source_combo",
                      "space_weather.local_file_path": "local_file_edit",
                      "space_weather.cache_dir": "cache_dir_edit",
                      "space_weather.atmosphere_model": "atmosphere_model_combo",
                      "space_weather.atmosphere_table": "atmosphere_table_combo",
                      "space_weather.atmosphere_table_file": "atmosphere_table_file_edit",
                      "space_weather.constant_density_kg_m3": "constant_density_spin",
                      "space_weather.forecast_percentile": "forecast_percentile_combo",
                      "space_weather.msfc_file_path": "msfc_file_edit"}

    def field_widget(self, path: str):
        """The widget for ``path`` ("sim_settings.duration_days"), or None."""
        name = self._FIELD_WIDGETS.get(path)
        return getattr(self, name, None) if name else None


    def field_title(self, code: str) -> str:
        """The form's title for the field ``code`` names, or ""."""
        return field_title(self.field_widget(code)) if code in self._FIELD_WIDGETS else ""

    def problem_text(self, message: str) -> str:
        """``message`` with its field codes as this form's titles."""
        return labelled(message, self.field_title)
    def clear_problem(self) -> None:
        """Hide the banner and unmark the field :meth:`show_problem` marked."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        self.problem_banner.hide()

    def show_problem(self, path: str, message: str, focus: bool = True, banner: bool = True) -> None:
        """Opens at a problem: the banner says what is wrong, and the field
        at ``path`` (when there is one) is marked, and shown and focused
        when ``focus`` (not while the user types in the form: a live form
        in the Scenario Editor marks a problem where it is, U-01).
        ``banner`` False: the field only, while the user is still typing in
        it (audit 2026-12 VC-06); the banner keeps what it showed."""
        if self._problem_field is not None:
            clear_field_error(self._problem_field)
            self._problem_field = None
        message = self.problem_text(message)
        if banner:
            self.problem_banner.show_problem(message)
        widget = self.field_widget(path)
        if widget is not None:
            show_field_error(widget, message)
            if focus:
                clear_on_edit(widget)
            self._problem_field = widget
            if focus:
                bring_into_view(widget)
