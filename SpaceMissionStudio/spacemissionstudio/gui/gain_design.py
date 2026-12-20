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
"""Gains from bandwidth and damping (42 review I42-02 step 2, decision GD-1):
the spacecraft form's group where the attitude loop's natural frequency and
damping ratio are typed, and K and P are worked out from them and the
spacecraft's inertia (``engine.control_gains.gains_for``).

The scenario keeps the design (``control_design``) and K and P; the run
applies K and P. While the group is on, K and P follow the design and the
inertia and cannot be typed over. A design opened with gains that no longer
match it (the inertia changed elsewhere, or the file was edited) keeps the
stored gains until the design is applied again, so opening and saving a form
never changes a run unasked."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton, QWidget

from ..engine import control_gains
from ..schema.scenario import (ControlDesignConfig, MAX_CONTROL_DESIGN_DAMPING, MAX_CONTROL_DESIGN_FREQUENCY_HZ)
from .param_form import ParamForm
from .theme import set_role
from .value_sheet import NoteList
from .widgets import ComboBox, precise_spin, set_off_reason

#: The inertia axis choices, as (code, label).
AXIS_LABELS = (("largest", "Largest moment of inertia"), ("mean", "Mean moment of inertia"),
               ("smallest", "Smallest moment of inertia"))
#: Why K and P cannot be typed while the design is on.
FOLLOWS_DESIGN = "Worked out from the bandwidth and damping above. Turn the design off to type it."
_GAINS = ("K", "P")


class GainDesignGroup(QGroupBox):
    """The checkable group "Gains from bandwidth and damping". ``gains`` is
    the form's control-gains ParamForm (K and P are written into it);
    ``inertia`` gives the form's row-major 3x3 inertia."""

    def __init__(self, design: ControlDesignConfig | None, gains: ParamForm, inertia: Callable[[], list],
                 parent: QWidget | None = None) -> None:
        super().__init__("Gains from bandwidth and damping", parent)
        self._gains = gains
        self._inertia = inertia
        self.setCheckable(True)
        self.setChecked(design is not None)
        self.setToolTip("On: K and P are worked out from the loop's natural frequency and damping ratio and this "
                        "spacecraft's inertia, and the file keeps both. Off: type K and P.")
        shown = design or ControlDesignConfig()
        form = QFormLayout(self)
        self.frequency_spin = precise_spin(1.0e-6, MAX_CONTROL_DESIGN_FREQUENCY_HZ, shown.natural_frequency_hz,
                                           decimals=4, step=0.005, suffix="Hz")
        self.frequency_spin.setToolTip("The natural frequency of the attitude loop for small turns: how fast it "
                                       "answers. Keep it below a tenth of the flight software rate.")
        form.addRow("Bandwidth", self.frequency_spin)
        self.damping_spin = precise_spin(0.01, MAX_CONTROL_DESIGN_DAMPING, shown.damping_ratio, decimals=3, step=0.05)
        self.damping_spin.setToolTip("1 settles without overshoot; 0.7 overshoots by about 5 % and settles sooner.")
        form.addRow("Damping ratio", self.damping_spin)
        self.axis_combo = ComboBox()
        for code, label in AXIS_LABELS:
            self.axis_combo.addItem(label, userData=code)
        self.axis_combo.setCurrentIndex(max(0, self.axis_combo.findData(shown.inertia_axis)))
        self.axis_combo.setToolTip("K and P are the same about every axis. On the largest moment, every axis gets "
                                   "at least this bandwidth and damping.")
        form.addRow("Design on", self.axis_combo)
        self.gains_label = set_role(QLabel(""), tone="secondary")
        self.gains_label.setWordWrap(True)
        form.addRow("", self.gains_label)
        self.stale_notes = NoteList("warning")
        self.apply_button = QPushButton("Apply design")
        self.apply_button.setAutoDefault(False)
        self.apply_button.setToolTip("Put the gains this design gives for the inertia now into K and P.")
        self.apply_button.clicked.connect(self.apply)
        stale_row = QHBoxLayout()
        stale_row.addWidget(self.stale_notes, 1)
        stale_row.addWidget(self.apply_button)
        form.addRow(stale_row)
        # A design opened with gains that match it follows from now on; one that does not keeps the stored
        # gains until it is applied again or edited (the run must not change because the form was opened).
        self._following = self.isChecked() and self.mismatch() is None
        self._seeded = design is not None  # a new design starts from the gains in force (_seed_from_gains)
        self.toggled.connect(self._on_toggled)
        self.frequency_spin.valueChanged.connect(self._on_design_edited)
        self.damping_spin.valueChanged.connect(self._on_design_edited)
        self.axis_combo.currentIndexChanged.connect(self._on_design_edited)
        gains.changed.connect(self._show_state)
        self._lock_gains(self.isChecked())
        self._show_state()

    # -- the design --------------------------------------------------------------------------------------------

    def design(self) -> ControlDesignConfig:
        """The design the fields hold (whether the group is on or not)."""
        return ControlDesignConfig(natural_frequency_hz=self.frequency_spin.value(),
                                   damping_ratio=self.damping_spin.value(),
                                   inertia_axis=self.axis_combo.currentData())

    def to_config(self) -> ControlDesignConfig | None:
        """The design for the file: None while the group is off."""
        return self.design() if self.isChecked() else None

    def designed_gains(self) -> dict[str, float] | None:
        """K and P this design gives for the form's inertia now."""
        return control_gains.design_gains(self.design(), self._inertia())

    def mismatch(self) -> str | None:
        """Why the form's K and P no longer match the design, or None."""
        try:
            params = self._gains.form_params()
        except ValueError:
            return None
        return control_gains.design_mismatch(self.design(), params, self._inertia())

    def apply(self) -> None:
        """Write the design's gains into K and P (ticked), and follow the
        design and the inertia from now on."""
        self._following = True
        gains = self.designed_gains()
        if gains is not None:
            for key in _GAINS:
                self._gains.set_value(key, gains[key], include=True)
        self._lock_gains(self.isChecked())  # ticking a gain turns its field on again
        self._show_state()

    def inertia_changed(self) -> None:
        """The form's inertia changed: K and P follow while the design is on."""
        if self.isChecked() and self._following:
            self.apply()
        else:
            self._show_state()

    # -- reactions ---------------------------------------------------------------------------------------------

    def _on_toggled(self, on: bool) -> None:
        self._lock_gains(on)
        if on:
            if not self._seeded:
                self._seed_from_gains()
            self.apply()
        else:
            self._show_state()

    def _seed_from_gains(self) -> None:
        """The first time the design is turned on, start it from what the
        gains in force give (to four figures), so turning it on keeps the
        loop as it was."""
        self._seeded = True
        inertia = self._inertia()
        moment = control_gains.design_inertia(inertia, self.axis_combo.currentData())
        try:
            gains = control_gains.applied_gains(self._gains.form_params(), inertia)
        except ValueError:
            return
        response = control_gains.axis_response("", gains["K"], gains["P"], moment) if moment else None
        if response is None:
            return
        for spin, value in ((self.frequency_spin, response.natural_frequency_hz), (self.damping_spin, response.damping)):
            spin.blockSignals(True)
            spin.setValue(min(spin.maximum(), max(spin.minimum(), float(f"{value:.4g}"))))
            spin.blockSignals(False)

    def _on_design_edited(self, *_args) -> None:
        self._seeded = True
        if self.isChecked():
            self.apply()

    def _lock_gains(self, locked: bool) -> None:
        """K and P (and their ticks) read-only while the design is on."""
        for key in _GAINS:
            for widget in (self._gains.widget(key), self._gains.include_box(key)):
                if widget is not None:
                    set_off_reason(widget, not locked, FOLLOWS_DESIGN)

    def _show_state(self) -> None:
        gains = self.designed_gains()
        moment = control_gains.design_inertia(self._inertia(), self.axis_combo.currentData())
        if gains is None or moment is None:
            self.gains_label.setText("The inertia needs three positive moments to work out K and P.")
        else:
            self.gains_label.setText(f"Gives K {gains['K']:.6g} N·m and P {gains['P']:.6g} N·m·s for a moment of "
                                     f"inertia of {moment:.4g} kg·m².")
        stale = self.mismatch() if self.isChecked() else None
        self.stale_notes.set_notes([stale[0].upper() + stale[1:] + "."] if stale else [])
        self.stale_notes.setVisible(bool(stale))
        self.apply_button.setVisible(bool(stale))
