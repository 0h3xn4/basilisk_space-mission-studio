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

"""MissionDashboardWidget: a live, at-a-glance telemetry readout for a
``schema.scenario.CommsPointingConfig`` spacecraft -- the GUI counterpart
to template '19' (``19_sun_pointing_comms_link.json``). Takes a plain
``engine.results.ResultSet`` (no Basilisk import in this module, same
"testable with synthetic data" convention as ``results_widget.py``) plus
an optional ``schema.scenario.Scenario`` (for the RF/power config needed
to recompute a live link-budget breakdown and a battery SOC percentage --
see :meth:`set_result`'s docstring for exactly what each unlocks).

Follows ``ResultsWidget``'s own ``set_result()``/``set_live_result()``
calling convention exactly, so ``gui/main_window.py`` can feed it from
the same ``RunWorker.progress``/``finished_ok``/``cancelled`` signals
with one more call alongside each existing ``results_widget`` one --
``engine.service.SimulationService.run_live()`` already re-derives the
FULL ``ResultSet`` (including this feature's own
``{sc}.comms_pointing.*`` series) on every progress chunk, so this widget
is "live" for free, the same way ``ResultsWidget`` already is.

Single-spacecraft assumption: this dashboard shows ONE spacecraft -- the
first one found carrying a ``{sc}.comms_pointing.active_mode`` series in
the given ``ResultSet`` (see :func:`_find_comms_pointing_spacecraft`).
Matches ``gui/template_wizard.py``'s own ``_sc()`` helper's documented
"every current wizard spec is single-spacecraft" precedent -- a future
multi-spacecraft version would need one panel per spacecraft, not a
change to this module's own per-spacecraft logic.
"""

from __future__ import annotations

import math

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..config import registry
from ..engine import link_budget, power_state
from ..engine.gaseous_attenuation import GaseousAttenuationError
from ..engine.results import ResultSet
from ..schema.scenario import Scenario
from .badges import ACCENT as _ACCENT_BADGE, DANGER as _DANGER_BADGE, MUTED as _MUTED_BADGE
from .badges import SUCCESS as _SUCCESS_BADGE, set_badge
from . import trace_affordance
from .calculation_panel import Explanation
from .theme import FORM_SPACING, SPACE, set_role
from .widgets import EmptyState


def _find_comms_pointing_spacecraft(result: ResultSet | None) -> str | None:
    """The first spacecraft name with a recorded
    ``{name}.comms_pointing.active_mode`` series, or ``None`` if the
    given result has none (e.g. no run yet, or a scenario with no
    ``comms_pointing`` spacecraft at all).
    """
    if result is None:
        return None
    suffix = ".comms_pointing.active_mode"
    for series_name in result.series:
        if series_name.endswith(suffix):
            return series_name[: -len(suffix)]
    return None


def _find_ground_station(result: ResultSet, spacecraft_name: str,
                          comms_pointing_target_ground_station: str | None = None) -> str | None:
    """The ground station this panel should show for ``spacecraft_name``.

    When ``comms_pointing_target_ground_station`` is given (the
    spacecraft's own ``schema.scenario.CommsPointingConfig.
    target_ground_station``, when a ``Scenario`` is available -- see
    :meth:`MissionDashboardWidget._refresh`) and that pair was actually
    recorded, it's used directly: a ``comms_pointing`` spacecraft has
    exactly one antenna under that mode arbitrator's control, so it is
    the ONLY ground station whose access/link-margin series mean
    anything for this panel, even if another station happens to be
    simultaneously, geometrically visible too (see
    ``engine.link_budget.link_margin_series``'s own docstring for the
    same reasoning on the engine side). Otherwise falls back to the
    FIRST ``{gs}.access_to_{sc}.has_access`` pairing found in
    ``result.series`` (e.g. no ``Scenario`` was given alongside this
    ``ResultSet``) -- matching this module's own single-spacecraft-panel
    scope (a spacecraft tracked by more than one ground station would
    need more than one RF panel, not handled here).
    """
    if comms_pointing_target_ground_station is not None:
        if f"{comms_pointing_target_ground_station}.access_to_{spacecraft_name}.has_access" in result.series:
            return comms_pointing_target_ground_station
        return None
    suffix = f".access_to_{spacecraft_name}.has_access"
    for series_name in result.series:
        if series_name.endswith(suffix):
            return series_name[: -len(suffix)]
    return None


NO_VALUE = "–"  # a figure the run does not give (an en dash, not "--": UI audit B4, UI-34)
_sample_index = power_state.sample_index  # the last sample at or before the time cursor, else the last one


def _latest(result: ResultSet, series_name: str, at_s: float | None = None) -> float | None:
    series = result.series.get(series_name)
    if series is None or series.data.shape[0] == 0:
        return None
    return float(series.data[_sample_index(series, at_s), 0])


def _card_form(box: QGroupBox) -> QFormLayout:
    """A card's form: values (and badges) at their natural width, not
    stretched into full-width bars."""
    form = QFormLayout(box)
    form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.FieldsStayAtSizeHint)
    form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    form.setHorizontalSpacing(FORM_SPACING["label"])
    form.setVerticalSpacing(FORM_SPACING["row"])
    return form


# The template the empty state opens: a Sun-pointing spacecraft with a ground-station link (Comms pointing).
DASHBOARD_TEMPLATE = "19_sun_pointing_comms_link.json"
_EMPTY_TEXT_BEFORE_A_RUN = "Run a scenario with Comms pointing (e.g. template 19) to see it here."
_EMPTY_TEXT_WITHOUT_COMMS = ("The run shown has no spacecraft with Comms pointing, so running it again leaves this "
                             "view empty. Template 19 has one; or turn on Comms pointing in a spacecraft's FSW "
                             "settings.")


class MissionDashboardWidget(QWidget):
    """``calculation_requested(Explanation)``: Show calculation was chosen
    for the link budget at the time cursor."""

    calculation_requested = Signal(object)
    run_requested = Signal()  # the empty state's Run (FA-6)
    # What if...: the link budget at the time cursor's geometry in Tools › Link Budget at a Geometry (FA-13),
    # {spacecraft, station, range_km, elevation_deg, pointing_deg} (the last three None without a link then).
    what_if_requested = Signal(dict)
    template_requested = Signal(str)  # its Open Template 19: the template's file name

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._link_inputs = None  # (range, rf_link, station, angle, the sources) of the budget shown
        self._what_if: dict | None = None  # the geometry What if... opens the link budget at
        self._power_inputs = None  # (spacecraft, battery capacity [W*h] or None, the cursor [s] or None)
        self._result: ResultSet | None = None
        self._scenario: Scenario | None = None
        self._cursor_s: float | None = None  # [s] the shared time cursor, or None (the latest sample)

        layout = QVBoxLayout(self)

        # The one empty state of the GUI (UI audit UI-15), in the middle of the tab.
        self._placeholder = EmptyState("No live telemetry yet", _EMPTY_TEXT_BEFORE_A_RUN, "Run")
        self.empty_run_button = self._placeholder.button  # secondary: the top bar's Run is the one accent (UI-03)
        self.empty_run_button.clicked.connect(self.run_requested)
        self._placeholder.add_action("Open Template 19").clicked.connect(self._on_open_template)
        layout.addWidget(self._placeholder, 1)

        # Cards sized to their content, in two columns (one when the pane
        # is narrow -- see resizeEvent), with spare height left below them
        # (real user feedback on clutter: the cards used to stretch to the
        # full tab height, ~85% empty).
        self._panels_grid = QGridLayout()
        self._panels_grid.setHorizontalSpacing(SPACE["md"])
        self._panels_grid.setVerticalSpacing(SPACE["md"])
        self._cards = QWidget()  # the cards and the spare height below them; hidden with the empty state
        cards = QVBoxLayout(self._cards)
        cards.setContentsMargins(0, 0, 0, 0)
        cards.addLayout(self._panels_grid)
        cards.addStretch(1)
        layout.addWidget(self._cards, 1)
        self._columns = 0

        # -- Operating state --------------------------------------------
        self._state_box = QGroupBox("Operating state")
        state_form = _card_form(self._state_box)
        self.sim_time_label = QLabel(NO_VALUE)
        self.mode_badge = QLabel(NO_VALUE)
        self.visibility_badge = QLabel(NO_VALUE)
        state_form.addRow("Sim time:", self.sim_time_label)
        state_form.addRow("Mode:", self.mode_badge)
        state_form.addRow("Ground station:", self.visibility_badge)

        # -- Attitude -----------------------------------------------------
        self._attitude_box = QGroupBox("Attitude")
        attitude_form = _card_form(self._attitude_box)
        self.pointing_error_label = QLabel(NO_VALUE)
        self.tracking_badge = QLabel(NO_VALUE)
        attitude_form.addRow("Pointing error:", self.pointing_error_label)
        attitude_form.addRow("Tracking:", self.tracking_badge)

        # -- Power ----------------------------------------------------------
        self._power_box = QGroupBox("Power")
        power_form = _card_form(self._power_box)
        self.battery_charge_label = QLabel(NO_VALUE)
        # A slim gauge with the percentage beside it: the old "67% SOC"
        # text drawn across the bar was grey on blue and hard to read.
        self.battery_soc_bar = QProgressBar()
        self.battery_soc_bar.setRange(0, 100)
        self.battery_soc_bar.setTextVisible(False)
        self.battery_soc_bar.setFixedSize(140, 10)  # [px]
        self.battery_soc_label = QLabel(NO_VALUE)
        soc_row = QWidget()
        soc_layout = QHBoxLayout(soc_row)
        soc_layout.setContentsMargins(0, 0, 0, 0)
        soc_layout.addWidget(self.battery_soc_bar)
        soc_layout.addWidget(self.battery_soc_label)
        self.net_power_label = QLabel(NO_VALUE)
        power_form.addRow("Battery charge:", self.battery_charge_label)
        power_form.addRow("State of charge:", soc_row)
        power_form.addRow("Net power:", self.net_power_label)
        self.power_calculation_button = QPushButton("Show calculation")
        self.power_calculation_button.setToolTip("How the battery charge, state of charge and net power at the "
                                                 "time cursor were read: each series and sample, and the capacity")
        self.power_calculation_button.setEnabled(False)
        self.power_calculation_button.clicked.connect(self.show_power_calculation)
        power_form.addRow(self.power_calculation_button)

        # -- RF link --------------------------------------------------------
        self._rf_box = QGroupBox("RF link")
        rf_form = _card_form(self._rf_box)
        self.link_status_badge = QLabel(NO_VALUE)
        self.slant_range_label = QLabel(NO_VALUE)
        self.eirp_label = QLabel(NO_VALUE)
        self.fspl_label = QLabel(NO_VALUE)
        self.pointing_loss_label = QLabel(NO_VALUE)
        self.atmospheric_loss_label = QLabel(NO_VALUE)  # shown with link.atmospheric_loss chosen only
        self.path_loss_label = QLabel(NO_VALUE)  # shown with a chosen attenuation table only (budgets.link_tables)
        self.received_power_label = QLabel(NO_VALUE)
        self.noise_label = QLabel(NO_VALUE)
        self.cn0_label = QLabel(NO_VALUE)
        self.ebno_label = QLabel(NO_VALUE)
        self.margin_label = QLabel(NO_VALUE)
        # The answer first (status, margin, range), then the link budget as
        # a muted breakdown: ten equally weighted rows hid the margin.
        set_role(self.margin_label, role="strong")
        rf_form.addRow("Link status:", self.link_status_badge)
        rf_form.addRow("Link margin:", self.margin_label)
        rf_form.addRow("Slant range:", self.slant_range_label)
        budget_heading = QLabel("Link budget")
        set_role(budget_heading, role="heading", tone="secondary")
        rf_form.addRow(budget_heading)
        for text, value_label in (("EIRP", self.eirp_label), ("Free-space path loss", self.fspl_label),
                                  ("Antenna pointing loss", self.pointing_loss_label),
                                  ("Atmospheric gases", self.atmospheric_loss_label),
                                  ("Attenuation table", self.path_loss_label),
                                  ("Received power", self.received_power_label), ("Noise (N0)", self.noise_label),
                                  ("C/N0", self.cn0_label), ("Eb/N0", self.ebno_label)):
            row_label = QLabel(f"{text}:")
            set_role(row_label, tone="secondary")
            set_role(value_label, tone="secondary")
            rf_form.addRow(row_label, value_label)
        self._rf_form = rf_form
        rf_form.setRowVisible(self.atmospheric_loss_label, False)
        rf_form.setRowVisible(self.path_loss_label, False)
        self.calculation_button = QPushButton("Show calculation")
        self.calculation_button.setToolTip("How the link budget at the time cursor was computed: each figure's "
                                           "equation, its inputs and their sources")
        self.calculation_button.setEnabled(False)
        self.calculation_button.clicked.connect(self.show_calculation)
        self.what_if_button = QPushButton("What if...")
        self.what_if_button.setToolTip("The link budget at another range, elevation or pointing error, starting "
                                       "from the time cursor's (Tools › Link budget at a geometry...)")
        self.what_if_button.setEnabled(False)
        self.what_if_button.clicked.connect(self._on_what_if)
        rf_buttons = QWidget()
        rf_buttons_row = QHBoxLayout(rf_buttons)
        rf_buttons_row.setContentsMargins(0, 0, 0, 0)
        rf_buttons_row.addWidget(self.calculation_button)
        rf_buttons_row.addWidget(self.what_if_button)
        rf_buttons_row.addStretch(1)
        rf_form.addRow(rf_buttons)
        self._arrange_cards(2)
        self._sample_series: dict[str, str] = {}  # the series each sample shown is read from, by its role
        # How was this computed? on each number (slice TR-R1a-15); the Show calculation buttons stay.
        show = self.calculation_requested.emit
        for label, key in ((self.margin_label, "margin"), (self.link_status_badge, "closes"),
                           (self.eirp_label, "eirp"), (self.fspl_label, "fspl"),
                           (self.pointing_loss_label, "pointing_loss"), (self.atmospheric_loss_label, "atmospheric_loss"),
                           (self.path_loss_label, "path_attenuation"),
                           (self.received_power_label, "received"), (self.noise_label, "n0"),
                           (self.cn0_label, "cn0"), (self.ebno_label, "ebno")):
            trace_affordance.install(label, lambda key=key: self.explanation(key), show, icon_shown=False)
        for label, key in ((self.battery_soc_label, "state_of_charge"), (self.net_power_label, "net_power"),
                           (self.battery_charge_label, "charge")):
            trace_affordance.install(label, lambda key=key: self.power_explanation(key), show, icon_shown=False)
        for label, role in ((self.pointing_error_label, "pointing"), (self.slant_range_label, "range"),
                            (self.mode_badge, "mode"), (self.visibility_badge, "access")):
            trace_affordance.install(label, lambda role=role: self.sample_explanation(role), show, icon_shown=False)

        self._set_panels_visible(False)

    _ONE_COLUMN_BELOW_PX = 760  # [px] narrower than this, cards stack in one column

    def _arrange_cards(self, columns: int) -> None:
        """Place the cards in ``columns`` independent stacks (1 or 2): each
        card keeps its own height instead of matching its row neighbour."""
        if columns == self._columns:
            return
        self._columns = columns
        while self._panels_grid.count():
            old_stack = self._panels_grid.takeAt(0).widget()
            for card in (self._state_box, self._attitude_box, self._power_box, self._rf_box):
                card.setParent(self)  # keep the cards; only the empty stack goes
            if old_stack is not None:
                old_stack.deleteLater()
        stacks = ([[self._state_box, self._attitude_box, self._power_box, self._rf_box]] if columns == 1
                  else [[self._state_box, self._attitude_box], [self._power_box, self._rf_box]])
        for column, cards in enumerate(stacks):
            stack = QWidget()
            stack_layout = QVBoxLayout(stack)
            stack_layout.setContentsMargins(0, 0, 0, 0)
            stack_layout.setSpacing(SPACE["md"])
            for card in cards:
                stack_layout.addWidget(card)
            stack_layout.addStretch(1)
            self._panels_grid.addWidget(stack, 0, column)
        for column in range(2):
            self._panels_grid.setColumnStretch(column, 1 if column < columns else 0)

    def resizeEvent(self, event):  # noqa: N802 -- Qt API name
        super().resizeEvent(event)
        self._arrange_cards(1 if event.size().width() < self._ONE_COLUMN_BELOW_PX else 2)

    def _show_empty_reason(self) -> None:
        """Before a run, Run and Open Template 19. After a run without a
        Comms pointing spacecraft, only Open Template 19, and why: running
        the same scenario again would leave the view empty (audit 2026-12
        UX-13)."""
        ran_without = self._result is not None
        self._placeholder.text_label.setText(_EMPTY_TEXT_WITHOUT_COMMS if ran_without else _EMPTY_TEXT_BEFORE_A_RUN)
        self.empty_run_button.setVisible(not ran_without)

    def _set_panels_visible(self, visible: bool) -> None:
        self._state_box.setVisible(visible)
        self._attitude_box.setVisible(visible)
        self._power_box.setVisible(visible)
        self._rf_box.setVisible(visible)
        self._placeholder.setVisible(not visible)
        self._cards.setVisible(visible)

    def explanation(self, key: str = "margin") -> Explanation | None:
        """The link budget's calculation at the time cursor, the figure
        ``key`` (of ``link_budget.link_budget_traces``) first: the margin
        for Show calculation; the budget's other figures are reached from
        it. None without a link, or without that figure."""
        if self._link_inputs is None:
            return None
        (range_m, rf_link, station, angle, range_source, angle_source, title, elevation_deg,
         elevation_source) = self._link_inputs
        traces = link_budget.link_budget_traces(range_m, rf_link, station, angle, self._scenario, range_source,
                                                angle_source, elevation_deg, elevation_source)
        first = traces.pop(key, None)
        return None if first is None else Explanation(title, [first, *traces.values()])

    def sample_explanation(self, role: str) -> Explanation | None:
        """The trace of the sample a card shows (``role``: "pointing",
        "range", "mode" or "access"), at the time cursor or the end of the
        run, with its series' lineage (``engine.point_trace``)."""
        from ..engine import lineage, point_trace

        name = self._sample_series.get(role)
        series = self._result.series.get(name) if self._result is not None and name else None
        if series is None or series.time_s.shape[0] == 0:
            return None
        try:
            trace = point_trace.at(self._result, name, 0, index=_sample_index(series, self._cursor_s))
        except (point_trace.PointTraceError, ValueError):
            return None
        made = self._result.lineage.get(name) or lineage.lineage_of(name, units=getattr(series, "units", ""))
        return Explanation(f"Dashboard: {name}", [trace], made)

    def show_calculation(self) -> None:
        explanation = self.explanation()
        if explanation is not None:
            self.calculation_requested.emit(explanation)

    def _on_what_if(self) -> None:
        if self._what_if is not None:
            self.what_if_requested.emit(dict(self._what_if))

    def power_explanation(self, first: str = "") -> Explanation | None:
        """How the Power card's figures were read at the time cursor: the
        figure ``first`` ("state_of_charge", "net_power" or "charge") first
        when given, else the state of charge when there is one, then the
        net power and the charge. None when the figure asked for has none."""
        if self._power_inputs is None or self._result is None:
            return None
        spacecraft, capacity_wh, at_s = self._power_inputs
        traces = power_state.battery_traces(self._result, spacecraft, capacity_wh, at_s)
        if not traces or (first and first not in traces):
            return None
        keys = ([first] if first else []) + [k for k in ("state_of_charge", "net_power", "charge") if k != first]
        return Explanation(f"Power: {spacecraft}", [traces[key] for key in keys if key in traces])

    def show_power_calculation(self) -> None:
        explanation = self.power_explanation()
        if explanation is not None:
            self.calculation_requested.emit(explanation)

    def _on_open_template(self) -> None:
        self.template_requested.emit(DASHBOARD_TEMPLATE)

    def set_time_cursor(self, cursor) -> None:
        """Show the values at ``cursor`` (a :class:`gui.time_cursor.TimeCursor`) instead of the latest."""
        cursor.changed.connect(self._on_cursor_changed)
        self._on_cursor_changed(cursor.time_s)

    def _on_cursor_changed(self, time_s: float | None) -> None:
        self._cursor_s = time_s
        self._refresh()

    def set_result(self, result: ResultSet | None, scenario: Scenario | None = None) -> None:
        self._result = result
        self._scenario = scenario
        self._refresh()

    def set_live_result(self, result: ResultSet, scenario: Scenario | None = None) -> None:
        """Updates the dashboard with one chunk's worth of a still
        -running simulation -- see ``ResultsWidget.set_live_result()``'s
        own docstring for the live-update story this mirrors. Unlike that
        method, this widget holds no per-series UI state to avoid
        rebuilding (there is no series picker here), so this is simply an
        alias for :meth:`set_result`.
        """
        self.set_result(result, scenario)

    def _refresh(self) -> None:
        sc_name = _find_comms_pointing_spacecraft(self._result)
        if sc_name is None:
            self._set_panels_visible(False)
            self._show_empty_reason()
            self._link_inputs = self._power_inputs = None
            self._sample_series = {}
            return
        self._set_panels_visible(True)
        result = self._result
        assert result is not None  # noqa: S101 -- type narrowing; _result is set when sc_name is

        sc_config = None
        if self._scenario is not None:
            sc_config = next((sc for sc in self._scenario.spacecraft if sc.name == sc_name), None)

        # -- Operating state --------------------------------------------
        self._sample_series = {"mode": f"{sc_name}.comms_pointing.active_mode",
                               "pointing": f"{sc_name}.comms_pointing.pointing_error_deg"}
        active_mode_series = result.series.get(f"{sc_name}.comms_pointing.active_mode")
        at_s = self._cursor_s  # the shared time cursor; None: the end of the run
        sim_time_s = float(active_mode_series.time_s[_sample_index(active_mode_series, at_s)]) \
            if active_mode_series is not None and active_mode_series.time_s.shape[0] > 0 else None
        self.sim_time_label.setText((f"{sim_time_s:,.1f} s" + (" (time cursor)" if at_s is not None else ""))
                                    if sim_time_s is not None else NO_VALUE)

        active_mode = _latest(result, f"{sc_name}.comms_pointing.active_mode", at_s)
        is_comms_mode = bool(active_mode is not None and active_mode > 0.5)
        if active_mode is None:
            self.mode_badge.setText("Unknown")
            set_badge(self.mode_badge, _MUTED_BADGE)
        elif is_comms_mode:
            self.mode_badge.setText("Ground-station-pointing")
            set_badge(self.mode_badge, _ACCENT_BADGE)
        else:
            self.mode_badge.setText("Sun-pointing")
            set_badge(self.mode_badge, _SUCCESS_BADGE)

        comms_target = sc_config.comms_pointing.target_ground_station \
            if sc_config is not None and sc_config.comms_pointing is not None else None
        gs_name = _find_ground_station(result, sc_name, comms_target)
        has_access = None
        slant_range_m = None
        elevation_deg = None
        if gs_name is not None:
            self._sample_series.update(range=f"{gs_name}.access_to_{sc_name}.slant_range",
                                       access=f"{gs_name}.access_to_{sc_name}.has_access")
            has_access_val = _latest(result, f"{gs_name}.access_to_{sc_name}.has_access", at_s)
            has_access = bool(has_access_val is not None and has_access_val > 0.5)
            slant_range_m = _latest(result, f"{gs_name}.access_to_{sc_name}.slant_range", at_s)
            elevation_rad = _latest(result, f"{gs_name}.access_to_{sc_name}.elevation", at_s)
            elevation_deg = math.degrees(elevation_rad) if elevation_rad is not None else None
        if has_access is None:
            self.visibility_badge.setText("Unknown")
            set_badge(self.visibility_badge, _MUTED_BADGE)
        elif has_access:
            self.visibility_badge.setText(f"In view of {gs_name}")
            set_badge(self.visibility_badge, _ACCENT_BADGE)
        else:
            self.visibility_badge.setText("No ground station in view")
            set_badge(self.visibility_badge, _MUTED_BADGE)

        # -- Attitude -----------------------------------------------------
        pointing_error_deg = _latest(result, f"{sc_name}.comms_pointing.pointing_error_deg", at_s)
        self.pointing_error_label.setText(
            f"{pointing_error_deg:.2f}°" if pointing_error_deg is not None else NO_VALUE
        )
        if pointing_error_deg is None:
            self.tracking_badge.setText("Unknown")
            set_badge(self.tracking_badge, _MUTED_BADGE)
        elif pointing_error_deg < registry.value("results.pointing_converged_deg", self._scenario):  # [deg]
            self.tracking_badge.setText("Converged")
            set_badge(self.tracking_badge, _SUCCESS_BADGE)
        else:
            self.tracking_badge.setText("Slewing")
            set_badge(self.tracking_badge, _ACCENT_BADGE)

        # -- Power ----------------------------------------------------------
        battery_charge_wh = _latest(result, f"{sc_name}.battery_charge", at_s)
        net_power_w = _latest(result, f"{sc_name}.battery_net_power", at_s)
        self.battery_charge_label.setText(f"{battery_charge_wh:.2f} Wh" if battery_charge_wh is not None else NO_VALUE)
        battery_capacity_wh = sc_config.power.battery_capacity_wh if sc_config is not None and \
            sc_config.power is not None else None
        self._power_inputs = (sc_name, battery_capacity_wh, at_s) \
            if battery_charge_wh is not None or net_power_w is not None else None
        self.power_calculation_button.setEnabled(self._power_inputs is not None)
        if battery_charge_wh is not None and battery_capacity_wh is not None and battery_capacity_wh > 0:
            soc_pct = power_state.state_of_charge_pct(battery_charge_wh, battery_capacity_wh)
            self.battery_soc_bar.setValue(int(round(soc_pct)))
            self.battery_soc_bar.setEnabled(True)
            self.battery_soc_label.setText(f"{soc_pct:.0f}%")
        else:
            self.battery_soc_bar.setValue(0)
            self.battery_soc_bar.setEnabled(False)
            self.battery_soc_label.setText(NO_VALUE)
        if net_power_w is not None:
            sign = "+" if net_power_w >= 0 else ""
            self.net_power_label.setText(f"{sign}{net_power_w:.2f} W")
            set_role(self.net_power_label, tone="normal" if net_power_w >= 0 else "critical")
        else:
            self.net_power_label.setText(NO_VALUE)
            set_role(self.net_power_label, tone=None)

        # -- RF link --------------------------------------------------------
        self._refresh_rf_link(sc_config, gs_name, has_access, is_comms_mode, slant_range_m, pointing_error_deg,
                              elevation_deg)

    def _refresh_rf_link(self, sc_config, gs_name: str | None, has_access: bool | None,
                          is_comms_mode: bool, slant_range_m: float | None,
                          pointing_error_deg: float | None, elevation_deg: float | None = None) -> None:
        atmospheric = link_budget.atmospheric_model(self._scenario) != "none"
        self._rf_form.setRowVisible(self.atmospheric_loss_label, atmospheric)
        self.slant_range_label.setText(f"{slant_range_m / 1000.0:,.1f} km" if slant_range_m is not None else NO_VALUE)

        rf_link = link_budget.effective_link(sc_config) if sc_config is not None else None
        path_table = getattr(rf_link, "path_table", None) is not None
        self._rf_form.setRowVisible(self.path_loss_label, path_table)
        gs_config = None
        if self._scenario is not None and gs_name is not None:
            gs_config = next((gs for gs in self._scenario.ground_stations if gs.name == gs_name), None)

        # Gated on has_access AND is_comms_mode -- matching
        # engine.link_budget.link_margin_series()'s own gating exactly
        # (see that function's docstring): real geometric access alone
        # does not mean the spacecraft has actually switched into
        # ground-station-pointing mode yet, so no link attempt -- and so
        # no breakdown -- should be shown while it's still Sun-pointing,
        # even if the ground station happens to already be visible.
        breakdown = None
        self._link_inputs = None
        self.calculation_button.setEnabled(False)
        self._what_if = ({"spacecraft": sc_config.name, "station": gs_config.name, "range_km": None,
                          "elevation_deg": None, "pointing_deg": None}
                         if rf_link is not None and gs_config is not None else None)
        self.what_if_button.setEnabled(self._what_if is not None)
        if rf_link is not None and gs_config is not None and slant_range_m is not None \
                and has_access and is_comms_mode and (elevation_deg is not None or not (atmospheric or path_table)):
            try:
                breakdown = link_budget.link_budget_breakdown(
                    slant_range_m, rf_link, gs_config, pointing_error_deg or 0.0, self._scenario, elevation_deg
                )
            except GaseousAttenuationError:  # Part 1 removed since the run: no budget to show
                breakdown = None
        if breakdown is not None:
            sc_name = sc_config.name
            at = "the time cursor" if self._cursor_s is not None else "the end of the run"
            range_source = f"last run: {gs_name}.access_to_{sc_name}.slant_range, at {at}"
            angle_source = (f"last run: {sc_name}.comms_pointing.pointing_error_deg, at {at}"
                            if pointing_error_deg is not None else "computed: no pointing series, taken as 0")
            elevation_source = f"last run: {gs_name}.access_to_{sc_name}.elevation, at {at}"
            self._link_inputs = (slant_range_m, rf_link, gs_config, pointing_error_deg or 0.0, range_source,
                                 angle_source, f"Link: {sc_name} to {gs_name}", elevation_deg, elevation_source)
            self.calculation_button.setEnabled(True)
            self._what_if.update(range_km=slant_range_m / 1000.0, elevation_deg=elevation_deg,
                                 pointing_deg=pointing_error_deg or 0.0)

        if breakdown is None:
            for label in (self.eirp_label, self.fspl_label, self.pointing_loss_label, self.atmospheric_loss_label,
                          self.path_loss_label, self.received_power_label, self.noise_label, self.cn0_label,
                          self.ebno_label, self.margin_label):
                label.setText(NO_VALUE)
            if has_access is None:
                self.link_status_badge.setText("Unknown")
                set_badge(self.link_status_badge, _MUTED_BADGE)
            elif not has_access:
                self.link_status_badge.setText("No access")
                set_badge(self.link_status_badge, _MUTED_BADGE)
            elif not is_comms_mode:
                # Real access exists, but the spacecraft hasn't
                # (mode-)switched its antenna to point at it yet -- the
                # "geometric visibility vs. actual RF link availability"
                # distinction this feature is built around.
                self.link_status_badge.setText("Not yet comms-pointing")
                set_badge(self.link_status_badge, _MUTED_BADGE)
            else:
                self.link_status_badge.setText("Link status unknown (no rf_link configured)")
                set_badge(self.link_status_badge, _MUTED_BADGE)
            return

        self.eirp_label.setText(f"{breakdown.eirp_dbw:.2f} dBW")
        self.fspl_label.setText(f"{breakdown.fspl_db:.2f} dB")
        self.pointing_loss_label.setText(f"{breakdown.pointing_loss_db:.2f} dB")
        self.atmospheric_loss_label.setText(f"{breakdown.atmospheric_loss_db:.2f} dB")
        self.path_loss_label.setText(f"{breakdown.path_table_loss_db:.2f} dB")
        self.received_power_label.setText(f"{breakdown.received_dbw:.2f} dBW")
        self.noise_label.setText(f"{breakdown.n0_dbw_hz:.2f} dBW/Hz")
        self.cn0_label.setText(f"{breakdown.cn0_db_hz:.2f} dB-Hz")
        self.ebno_label.setText(f"{breakdown.ebno_db:.2f} dB")
        self.margin_label.setText(f"{breakdown.margin_db:.2f} dB")
        if not link_budget.link_closes(breakdown.margin_db, self._scenario):
            self.link_status_badge.setText("Link degraded")
            set_badge(self.link_status_badge, _DANGER_BADGE)
        else:
            self.link_status_badge.setText("Link OK")
            set_badge(self.link_status_badge, _SUCCESS_BADGE)
