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

"""One command for the flight software of the run, sent through cFS: chosen
from a list, with the names of the modes, wheels, devices and parameters. The
dialog shows its octets before it goes (docs/cfs/CFS_PLAN.md, section 10.4)."""

from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QLabel, QVBoxLayout, QWidget

from ..cfs.errors import CfsError
from ..cfs.flight_software import FlightSoftware
from ..cfs.messages import ANY_MODE, FIRST_PROGRAM_COMMAND, command_arguments
from . import units
from .theme import SPACE, set_role
from .widgets import ComboBox, NumberField

#: What each command does, in one line.
MEANINGS = {
    "NOOP": "Answers with an event. Use it to see that a command arrives.",
    "RESET_COUNTERS": "Sets the counts of commands to 0.",
    "RESET": "Resets each module of the flight software at the next step.",
    "ENABLE": "The flight software acts on the actuators, as at the start.",
    "DISABLE": "The actuators get 0 from the flight software.",
    "SET_PARAMETER": "Changes a number of a module of the flight software.",
    "DUMP_PARAMETERS": "Sends the value of each parameter to cFS.",
    "SET_MODE": "Changes the attitude mode.",
    "SET_WHEEL_AVAILABLE": "Tells the flight software whether it can use a wheel.",
    "SET_DEVICE_POWER": "Switches an instrument or the transmitter.",
}


class CfsCommandDialog(QDialog):
    """The dialog (module docstring)."""

    def __init__(self, software: FlightSoftware, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Send a command through cFS")
        self.software = software
        layout = QVBoxLayout(self)
        layout.setSpacing(SPACE["md"])
        self.form = QFormLayout()
        self.command_combo = ComboBox()
        for code, name, _layout, _names in software.commands:
            if code >= FIRST_PROGRAM_COMMAND:
                self.command_combo.addItem(f"{name} (of the program)", str(code))
            elif software.takes(name):
                self.command_combo.addItem(name, name)
        self.form.addRow("Command", self.command_combo)
        self.meaning_label = set_role(QLabel(), tone="secondary")
        self.meaning_label.setWordWrap(True)
        self.form.addRow("", self.meaning_label)
        self._build_arguments()
        self.octets_label = set_role(QLabel(), role="code")
        self.octets_label.setWordWrap(True)
        self.form.addRow("Octets", self.octets_label)
        layout.addLayout(self.form)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Send")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.command_combo.currentIndexChanged.connect(lambda _index: self._show())
        self._show()

    def _build_arguments(self) -> None:
        """A field for each argument that any command has; :meth:`_show` keeps those of the command chosen."""
        software = self.software
        self.fields: dict[str, QWidget] = {
            "mode": _choices(enumerate(software.modes)),
            "from_mode": _choices([(ANY_MODE, "Any mode"), *enumerate(software.modes)]),
            "wheel": _choices((number, f"Wheel {number}") for number in range(software.wheels)),
            "available": _choices([(1, "Available"), (0, "Not available")]),
            "device": _choices(enumerate(software.devices)),
            "on": _choices([(1, "On"), (0, "Off")]),
            "number": _choices((each.number, each.name) for each in software.parameters),
            "value": NumberField("", -1.0e12, 1.0e12, decimals=9),
        }
        most = max((each.arguments for each in software.program), default=0)
        for place in range(1, most + 1):
            self.fields[f"argument_{place}"] = NumberField("", -1.0e12, 1.0e12, decimals=9)
        labels = {"mode": "Mode", "from_mode": "Only while in force", "wheel": "Reaction wheel", "available": "It is",
                  "device": "Device", "on": "Switch it", "number": "Parameter", "value": "Value"}
        labels |= {f"argument_{place}": f"Number {place}" for place in range(1, most + 1)}
        for name, field in self.fields.items():
            field.setAccessibleName(labels[name])
            self.form.addRow(labels[name], field)
            signal = field.valueChanged if isinstance(field, NumberField) else field.currentIndexChanged
            signal.connect(lambda *_: self._show_octets())
        self.fields["number"].currentIndexChanged.connect(lambda _index: self._show_parameter())

    @property
    def command(self) -> str:
        """The name of a command of the link, or the function code of one of the program."""
        return self.command_combo.currentData()

    def _names(self) -> tuple[str, ...]:
        return next((names for code, name, _layout, names in self.software.commands if self.command in (name, str(code))), ())

    def choice(self) -> tuple[str, list]:
        """The command and its arguments, as ``cfs.describe.send`` takes them."""
        fields = [self.fields[name] for name in self._names()]
        return self.command, [field.value() if isinstance(field, NumberField) else field.currentData() for field in fields]

    def _show(self) -> None:
        names = self._names()
        for name, field in self.fields.items():
            self.form.setRowVisible(field, name in names)
        self.meaning_label.setText(MEANINGS.get(self.command) or self._meaning_of_program())
        self._show_parameter()

    def _meaning_of_program(self) -> str:
        """What the program says about its command."""
        return self.software.program[int(self.command) - FIRST_PROGRAM_COMMAND].description or "A command of your own program."

    def _show_parameter(self) -> None:
        """The value of the parameter at the start of the run, and its unit."""
        if self.command == "SET_PARAMETER" and self.software.parameters:
            parameter = self.software.parameters[max(0, self.fields["number"].currentIndex())]
            field = self.fields["value"]
            field.setSuffix(units.suffix(parameter.unit))
            field.setValue(parameter.value)
            after = " It takes a new value only at a RESET: send RESET after this command." if parameter.needs_reset else ""
            self.meaning_label.setText(f"{MEANINGS['SET_PARAMETER']} {parameter.description}{after}")
        self._show_octets()

    def _show_octets(self) -> None:
        try:
            code, arguments = command_arguments(*self.choice())
        except CfsError as exc:
            self.octets_label.setText(str(exc))
            return
        self.octets_label.setText(f"0x{self.software.command_base:04X}, function code {code}"
                                  + (f": {arguments.hex(' ').upper()}" if arguments else ""))


def _choices(items) -> ComboBox:
    combo = ComboBox()
    for value, text in items:
        combo.addItem(text, value)
    return combo
