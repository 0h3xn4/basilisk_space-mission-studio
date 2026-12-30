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

"""The switch between the pointing modes in a run with cFS: ``ModeSwitch`` in
C++ (``cpp/cfs/modeSwitch.cpp``), as ``engine.mode_manager.ModeManager`` is
for a run without one. A command can set the mode only in this one."""

from __future__ import annotations

import sys
from types import SimpleNamespace
from typing import Any

from ..engine import step_modules
from ..ground_link.extension import extension
from ..schema.flight_software import ANY_MODE, MODE_SIGNAL_NAMES  # the order of ``ModeSwitch::Signal``


class _LogInterval:
    """``ModeManager.logThinner`` of a switch in C++."""

    def __init__(self, switch):
        self._switch = switch

    @property
    def intervalS(self) -> float:  # noqa: N802 -- the name in engine.orbit_maintenance.LogThinner
        return self._switch.record_interval_s

    @intervalS.setter
    def intervalS(self, value: float) -> None:  # noqa: N802
        self._switch.record_interval_s = float(value)


class Switch(step_modules.Twin):
    """What the service and the results read of ``ModeManager``, of a module ``ModeSwitch``."""

    # Basilisk lets a module have only the attributes that its class has.
    names: Any = ()
    transitions = guidance = guidInMsgs = ()
    logThinner: Any = None
    addMode: Any  # of the C++ module
    addTransition: Any
    clearTransitions: Any
    AnyMode: Any
    switchLog: Any

    def __init__(self, name: str, names: list[str], transitions: list, record_interval_s: float = 0.0) -> None:
        super().__init__()
        ext: Any = sys.modules[self.__class__.addMode.__module__]  # the extension that has this switch
        self.ModelTag = name
        self.names, self.transitions = list(names), list(transitions)
        self.record_interval_s = record_interval_s
        self.logThinner = _LogInterval(self)
        self.guidance = [ext.ModeGuidance() for _ in names]
        self.guidInMsgs = [guidance.guidInMsg for guidance in self.guidance]
        for guidance in self.guidance:
            self.addMode(guidance)
        self._python = SimpleNamespace(transitions=self.transitions)  # what an override can change
        self._set_numbers(self._python)

    def _set_numbers(self, python) -> None:
        names = self.names
        self.clearTransitions()
        for each in python.transitions:
            start = self.AnyMode if each.from_mode == ANY_MODE else names.index(each.from_mode)
            self.addTransition(start, names.index(each.to_mode), MODE_SIGNAL_NAMES.index(each.signal), each.test == "above",
                               float(each.value), float(each.hold_s))

    @property
    def switches(self) -> list[tuple[float, int, int]]:
        """[s], transition (-1: a command), mode."""
        log = list(self.switchLog)
        return [(log[i], int(log[i + 1]), int(log[i + 2])) for i in range(0, len(log), 3)]


def make(name: str, names: list[str], transitions: list, record_interval_s: float = 0.0):
    """The switch; the arguments and the parts of ``ModeManager``."""
    return type("ModeSwitch", (Switch, extension().ModeSwitch), {})(name, names, transitions, record_interval_s)
