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
"""The spacecraft form's group "Controller" (decision CTL-1): which law
turns the attitude error into a torque, its values, and a low-pass filter
on the torque.

The choice is kept in the control modules of the spacecraft's
``flight_software.chain`` (``schema.attitude_controllers``). The chain's
other parts (reference modules, further modes) are edited in Software ›
Modules and modes and stay as they are here. The same widget stands in the
C++ page Attitude, in the place that the page keeps for it; its rows are the
C++ ones (:class:`.param_form.ParamForm`)."""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from types import SimpleNamespace

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QFormLayout, QGroupBox, QLabel, QVBoxLayout, QWidget

from ..engine import control_gains, controller_extension, designed_controller
from ..schema import attitude_controllers as controllers
from ..schema.flight_software import CHAIN_MODULES, DESIGNED, FlightSoftwareConfig, FswModuleConfig, ModuleParameter
from .controller_design import DesignForm
from .display_units import RAD_TO_DEG, file_value, set_file_value
from .field_paths import scope, tag
from .param_form import ParamForm
from .pointing_modes import PointingParam
from .theme import FORM_SPACING, set_role
from .value_sheet import NoteList, ValueTable
from .widgets import ComboBox, precise_spin, set_off_reason

#: A new filter's cut-off frequency is this many times the loop's natural frequency: the loop loses few degrees of phase.
FILTER_OVER_BANDWIDTH = 10.0  # [-]
_HZ_PER_RAD_S = 1.0 / (2.0 * math.pi)
_LABELS = {"K": "Attitude gain K", "P": "Rate gain P", "K1": "Steering gain K1", "K3": "Steering gain K3",
           "omega_max": "Largest rate", "Ki": "Integral gain Ki", "integralLimit": "Integral limit",
           "knownTorquePntB_B": "Known outside torque"}
_HEADINGS = {"mrpSteering": "Steering law", "prvSteering": "Steering law", "rateServoFullNonlinear": "Rate servo"}
_NO_MODE = "Off: the controller needs a pointing mode. Choose one in FSW mode."
_OWN_LAW = "Off: this FSW mode has its own controller."


def _specs(parameters: tuple[ModuleParameter, ...], gains: dict[str, float]) -> list[PointingParam]:
    """The rows of a module's values. A value without a tick has the
    default: the catalogue's, or the one of ``gains`` for the inertia."""
    specs = []
    for p in parameters:
        default = gains[p.name] if p.from_inertia else p.default
        factor = RAD_TO_DEG if p.unit == "rad/s" else 1.0  # a rate is shown in deg/s, a default to four figures
        example = list(default) if isinstance(default, tuple) else float(f"{default * factor:.4g}") / factor
        origin = " (unticked: from the inertia)" if p.from_inertia else ""
        specs.append(PointingParam(p.name, False, example, f"{p.description} [{p.unit}]{origin}", normalizable=False,
                                   label=_LABELS[p.name]))
    return specs


def _in_file(spec: ModuleParameter, value):
    return [float(v) for v in value] if spec.size > 1 else float(value)


class ControllerGroup(QGroupBox):
    """The group (module docstring). ``section``: the spacecraft's
    ``flight_software``; ``inertia`` gives the form's row-major 3x3
    inertia, ``control_params`` its control gains, ``step`` the flight
    software step [s] or None."""

    changed = Signal()

    def __init__(self, section: FlightSoftwareConfig | None, inertia: Callable[[], list],
                 control_params: Callable[[], dict], step: Callable[[], float | None],
                 parent: QWidget | None = None) -> None:
        super().__init__("Controller", parent)
        self._section = copy.deepcopy(section)
        self._inertia, self._control_params, self._step = inertia, control_params, step
        self._chosen = controllers.chosen(section)
        self._left: dict[str, list] = {}  # code: the controller's modules when another one was chosen
        self.param_forms: dict[str, ParamForm] = {}  # by the module
        self.design_form: DesignForm | None = None  # of the user's own design
        column = QVBoxLayout(self)
        column.setSpacing(FORM_SPACING["row"])
        form = QFormLayout()
        self.combo = ComboBox()
        for controller in controllers.CONTROLLERS:
            self.combo.addItem(controller.title, userData=controller.code)
        if self._chosen.code == controllers.OWN:
            self.combo.addItem("Own chain (Software › Modules and modes)", userData=controllers.OWN)
        self.combo.setCurrentIndex(self.combo.findData(self._chosen.code))
        self.combo.setToolTip("The law that turns the attitude error into the torque that the actuators give. The "
                              "pointing mode above says where to point; the controller says how to get there.\n"
                              "Basilisk: mrpFeedback, mrpPD, mrpSteering, prvSteering, rateServoFullNonlinear.")
        tag(self.combo, "flight_software.chain")
        form.addRow("Controller", self.combo)
        column.addLayout(form)
        self.summary = set_role(QLabel(""), tone="secondary")
        self.summary.setWordWrap(True)
        column.addWidget(self.summary)
        self._rows = QVBoxLayout()
        self._rows.setSpacing(FORM_SPACING["row"])
        column.addLayout(self._rows)
        filter_form = QFormLayout()
        self.filter_check = QCheckBox("Low-pass filter on the torque")
        self.filter_check.setChecked(self._chosen.filter is not None)
        self.filter_spin = precise_spin(1.0e-6, 1.0e4, 1.0, decimals=4, step=0.01, suffix="Hz")
        tip = ("wc: the cut-off frequency of a filter on the torque command, after the controller. It takes out sensor "
               "noise and also slows the loop: keep it well above the loop's natural frequency.\n"
               "Shown in Hz, saved in the scenario in rad/s. Basilisk: lowPassFilterTorqueCommand.")
        self.filter_check.setToolTip(tip)
        self.filter_spin.setToolTip(tip)
        if self._chosen.filter is not None:
            set_file_value(self.filter_spin, float(self._chosen.filter.params["wc"]), _HZ_PER_RAD_S)
        tag(self.filter_check, "flight_software.chain")
        filter_form.addRow(self.filter_check, self.filter_spin)
        column.addLayout(filter_form)
        self.response_table = ValueTable(
            "What this controller gives", ["Axis", "Frequency [Hz]", "Damping", "Settling [s]", "Overshoot [%]"],
            numeric=(1, 2, 3, 4),
            note="Small turns about each body axis, settling to 2 % of the first error. The largest rate, the filter, "
                 "the actuator limits and the flight software step are left out. "
                 "Attitude › Controller test runs them, and also a law that you write in C.")
        self.response_table.note_label.setWordWrap(True)
        column.addWidget(self.response_table)
        self.notes = NoteList("warning")
        column.addWidget(self.notes)
        self._show_rows()
        self.combo.currentIndexChanged.connect(self._on_chosen)
        self.filter_check.toggled.connect(self._on_filter)
        self.filter_spin.valueChanged.connect(self._on_edited)
        self.filter_spin.setEnabled(self.filter_check.isChecked())

    # -- the section -------------------------------------------------------------------------------------------

    def section(self) -> FlightSoftwareConfig | None:
        """The spacecraft's ``flight_software`` with what the group shows."""
        return controllers.with_controller(self._section, self.controller())

    def controller(self) -> controllers.ChosenController:
        """The controller that the group shows."""
        code = self.combo.currentData()
        modules = self._shown_modules()
        filter_ = None
        if self.filter_check.isChecked():
            before = self._chosen.filter.params if self._chosen.filter is not None else {}
            filter_ = FswModuleConfig(controllers.FILTER, before | {"wc": file_value(self.filter_spin, _HZ_PER_RAD_S)})
        return controllers.ChosenController(code, modules, filter_)

    def _shown_modules(self) -> list[FswModuleConfig]:
        """The controller's modules with the values shown."""
        return [FswModuleConfig(m.module, self._values(m),
                                self.design_form.config() if m.design is not None and self.design_form is not None
                                else copy.deepcopy(m.design)) for m in self._chosen.modules]

    def _values(self, module: FswModuleConfig) -> dict:
        if module.module not in self.param_forms:  # an own chain is not edited here
            return dict(module.params)
        spec = {p.name: p for p in CHAIN_MODULES[module.module].parameters}
        shown = self.param_forms[module.module].params()
        # A value that is as it was stays as the file has it.
        return {key: module.params[key] if key in module.params and module.params[key] == value
                else _in_file(spec[key], value) for key, value in shown.items()}

    def uses_control_gains(self) -> bool:
        """Whether the form's control gains control the spacecraft."""
        return controllers.uses_control_gains(self.section())

    # -- reactions ---------------------------------------------------------------------------------------------

    def set_mode(self, fsw_mode: str | None) -> None:
        """The pointing mode: without one, or with one that has its own law,
        no controller can be chosen. A choice made before stays editable, so
        that it can be taken back."""
        has_own = fsw_mode in controllers.MODES_WITH_OWN_CONTROLLER
        off = fsw_mode is None or (has_own and self._chosen.code == controllers.STANDARD
                                   and not self.filter_check.isChecked())
        set_off_reason(self, not off, _NO_MODE if fsw_mode is None else _OWN_LAW)

    def _on_chosen(self, _index: int) -> None:
        self._left[self._chosen.code] = self._shown_modules()
        filter_ = self.controller().filter
        before = SimpleNamespace(control_params=self._control_params(),
                                 flight_software=controllers.with_controller(
                                     self._section, controllers.ChosenController(self._chosen.code, self._shown_modules())))
        code = self.combo.currentData()
        modules = self._left.get(code)
        if modules is None and code == DESIGNED:  # it starts as the controller before it
            modules = [FswModuleConfig(DESIGNED, design=designed_controller.like(before, self._inertia()))]
        self._chosen = controllers.new(code) if modules is None else controllers.ChosenController(code, modules)
        self._chosen.filter = filter_
        self._show_rows()
        self.changed.emit()

    def _on_filter(self, on: bool) -> None:
        self.filter_spin.setEnabled(on)
        if on and self._chosen.filter is None:
            responses = self._responses()
            if responses:  # else the field's own first value
                fastest = max(r.natural_frequency_hz for r in responses)
                value = FILTER_OVER_BANDWIDTH * fastest  # [Hz]
                step = self._step()  # [s]
                if step:  # below half of the flight software's rate, with room
                    value = min(value, 0.4 / step)
                self.filter_spin.blockSignals(True)
                self.filter_spin.setValue(float(f"{value:.3g}"))
                self.filter_spin.blockSignals(False)
        self._on_edited()

    def _on_edited(self, *_args) -> None:
        self.show_response()
        self.changed.emit()

    def _show_rows(self) -> None:
        """The rows of the values of the controller chosen."""
        while self._rows.count():
            widget = self._rows.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.param_forms, self.design_form = {}, None
        code = self._chosen.code
        in_table = code == DESIGNED and self._chosen.filter is None  # the user's own design has its filters in its table
        self.filter_check.setVisible(not in_table)
        self.filter_spin.setVisible(not in_table)
        own = code == controllers.OWN
        self.summary.setText(
            f"{', '.join(m.module for m in self._chosen.modules)}. Its values are in Software › Modules and modes."
            if own else controllers.BY_CODE[code].summary)
        before = len(self._section.modules("reference")) if self._section is not None else 0
        gains = self._default_gains()
        for index, module in enumerate(self._chosen.modules if not own else []):
            if module.design is not None:
                self.design_form = DesignForm(module.design, self._inertia, self._step,
                                              f"flight_software.chain[{before + index}].design")
                self.design_form.changed.connect(self._on_edited)
                self._rows.addWidget(self.design_form)
                continue
            if len(self._chosen.modules) > 1:
                self._rows.addWidget(set_role(QLabel(_HEADINGS[module.module]), role="heading", tone="secondary"))
            rows = ParamForm()
            scope(rows, f"flight_software.chain[{before + index}].params")
            rows.set_specs(_specs(CHAIN_MODULES[module.module].parameters, gains), module.params, group_headings=False)
            rows.changed.connect(self._on_edited)
            self._rows.addWidget(rows)
            self.param_forms[module.module] = rows
        tag(self.filter_spin, f"flight_software.chain[{before + len(self._chosen.modules)}].params.wc")
        self.show_response()

    def _default_gains(self) -> dict[str, float]:
        gains = control_gains.default_mrp_gains_for_inertia(self._inertia())
        return {key: float(f"{value:.4g}") for key, value in gains.items()}

    def inertia_changed(self) -> None:
        """The form's inertia changed: the gains without a tick follow it."""
        for rows in self.param_forms.values():
            for key, value in self._default_gains().items():
                box = rows.include_box(key)
                if box is not None and not box.isChecked():
                    rows.blockSignals(True)
                    rows.set_value(key, value, include=False)
                    rows.blockSignals(False)
        self.show_response()

    def _loop(self) -> SimpleNamespace:
        return SimpleNamespace(control_params=self._control_params(), flight_software=self.section())

    def _responses(self) -> list:
        return control_gains.loop_response(self._loop(), self._inertia())

    def show_response(self) -> None:
        """What the controller gives about each body axis, and what is wrong
        with it. The standard one has this under its gains."""
        if self.design_form is not None:  # it has a read-out of its own, with its margins
            self.design_form.show_response()
            self.notes.set_notes([] if controller_extension.installed() else [controller_extension.MISSING])
            self.notes.setVisible(not controller_extension.installed())
            self.response_table.setVisible(False)
            return
        if self.uses_control_gains():
            self.response_table.setVisible(False)
            self.notes.set_notes([])
            self.notes.setVisible(False)
            return
        responses = self._responses()
        self.response_table.set_rows(control_gains.response_rows(responses))
        self.response_table.setVisible(bool(responses))
        notes = control_gains.gain_warnings(responses, self._step())
        if len(responses) < 3 and any(m.module == "rateServoFullNonlinear" for m in self._chosen.modules):
            notes.insert(0, "The steering law is too fast for the rate servo, so the attitude does not settle: make "
                            "the steering gain K1 smaller or the rate gain P larger.")
        self.notes.set_notes(notes)
        self.notes.setVisible(bool(notes))
