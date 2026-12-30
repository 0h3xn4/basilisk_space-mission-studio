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
"""The attitude controllers that a user can choose for a spacecraft
(step 1 of "choose, design, program", decision CTL-1): each is a set of
control modules of ``schema.flight_software``'s catalogue, so the choice is
kept in the section ``flight_software.chain`` that the file has already.

* ``mrpFeedback``: the app's standard controller, with the spacecraft's
  ``control_params``. No control module in the chain.
* ``mrpPD``, ``mrpSteering`` and ``prvSteering``: Basilisk's modules of
  those names; a steering law has its rate servo after it.
* :data:`DESIGNED`: the user's own table (``schema.designed_controller``).

Each can have a low-pass filter on its torque command. A chain with other
control modules is :data:`OWN`: it is edited in Software › Modules and
modes. The chain's reference modules, the further modes and their changes
stay as they are when the controller changes.

Pure data, no Basilisk import.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field

from .flight_software import CHAIN_MODULES, CONTROL, DESIGNED, FlightSoftwareConfig, FswModuleConfig

STANDARD = "mrpFeedback"
OWN = "own"
FILTER = "lowPassFilterTorqueCommand"
#: The pointing modes with a controller of their own, which a chain cannot replace.
MODES_WITH_OWN_CONTROLLER = ("spinStabilised", "momentumBias")


@dataclass(frozen=True)
class Controller:
    """One controller of the list: ``code`` names it (its first module),
    ``modules`` are its control modules in order, ``short`` its title in a
    table or a legend."""

    code: str
    title: str
    short: str
    modules: tuple[str, ...]
    summary: str


CONTROLLERS = (
    Controller(STANDARD, "MRP feedback (standard)", "MRP feedback", (),
               "A torque from the attitude error and the rate error, with an integral term if you turn it on. It "
               "suits most spacecraft. Its gains are below."),
    Controller("mrpPD", "MRP feedback without an integral term", "No integral term", ("mrpPD",),
               "The standard law without its integral term. It takes no account of the wheels' spin."),
    Controller("mrpSteering", "Steering law (MRP) with a rate servo", "Steering law",
               ("mrpSteering", "rateServoFullNonlinear"),
               "The steering law turns the attitude error into a rate, never above the largest rate that you give for an axis. The "
               "rate servo makes the body follow that rate. Use it where the turn rate has a limit."),
    Controller("prvSteering", "Steering law (shortest turn) with a rate servo", "Steering, shortest turn",
               ("prvSteering", "rateServoFullNonlinear"),
               "As the steering law above, but the rate is along the shortest turn to the target attitude."),
    Controller(DESIGNED, "Your own design", "Your design", (DESIGNED,),
               "Your own gains for each axis, a gain matrix or a state space, with filters and limits. It starts with "
               "the gains of the controller before it."),
)
BY_CODE = {controller.code: controller for controller in CONTROLLERS}
#: Those that a test compares with the spacecraft's own: they have values without a table from the user.
COMPARED = tuple(controller for controller in CONTROLLERS if controller.code != DESIGNED)


@dataclass
class ChosenController:
    """What a chain controls the attitude with: ``modules`` are copies of
    its control modules without the last filter, ``filter`` that filter."""

    code: str = STANDARD
    modules: list = field(default_factory=list)  # list[FswModuleConfig]
    filter: FswModuleConfig | None = None

    @property
    def title(self) -> str:
        if self.code in BY_CODE:
            return BY_CODE[self.code].title
        return "Own chain: " + ", ".join(m.module for m in self.modules)

    @property
    def short(self) -> str:
        return BY_CODE[self.code].short if self.code in BY_CODE else "Own chain"


def chosen(section: FlightSoftwareConfig | None) -> ChosenController:
    """The controller of ``section`` (None: the standard one)."""
    modules = copy.deepcopy(section.modules(CONTROL)) if section is not None else []
    last = modules.pop() if modules and modules[-1].module == FILTER else None
    kinds = tuple(m.module for m in modules)
    code = next((c.code for c in CONTROLLERS if c.modules == kinds), OWN)
    return ChosenController(code, modules, last)


def new(code: str) -> ChosenController:
    """The controller ``code`` with the catalogue's values. The user's own
    design has none: its table comes from ``engine.designed_controller.like``."""
    return ChosenController(code, [FswModuleConfig(kind) for kind in BY_CODE[code].modules])


def with_controller(section: FlightSoftwareConfig | None, controller: ChosenController) -> FlightSoftwareConfig | None:
    """``section`` with ``controller`` in place of its control modules; None
    when nothing is left in it. ``section`` itself stays as it is."""
    result = copy.deepcopy(section) if section is not None else FlightSoftwareConfig()
    kept = [m for m in result.chain if CHAIN_MODULES[m.module].stage != CONTROL]
    result.chain = kept + copy.deepcopy([*controller.modules, *([controller.filter] if controller.filter else [])])
    return None if result.empty else result


def uses_control_gains(section: FlightSoftwareConfig | None) -> bool:
    """Whether the spacecraft's ``control_params`` control it: the chain has
    no control module, or its first one reads a torque (a filter)."""
    modules = section.modules(CONTROL) if section is not None else []
    return not modules or "CmdTorqueBodyMsg" in CHAIN_MODULES[modules[0].module].inputs
