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
"""A control law that the user writes in C, in the place of the
spacecraft's controller (step 3 of "choose, design, program", decision
CTL-9).

:func:`with_own_law` gives a capture of the flight software in which the
module ``userController`` (``app_modules/userController.c``) stands for the
control modules. The guidance before them, a torque filter after them and
the mapping to the wheels or thrusters stay as they are, and so do the
ports, so that the program flies in a SIL run like an export.
:func:`law_part` writes that flight software; ``control_law.c`` is the
user's.
"""

from __future__ import annotations

from dataclasses import replace

from ..schema.flight_software import DESIGNED
from .model import FswCapture, InputLink, ModuleInstance, Param

MODULE = "userController"
HEADER = "app_modules/control_law.h"
#: What a control law of the user stands for. A filter on the torque is not one: it stays.
REPLACED = ("mrpFeedback", "mrpPD", "mrpSteering", "prvSteering", "rateServoFullNonlinear", DESIGNED)
_TORQUE = "CmdTorqueBody"
_INPUTS = (("guidInMsg", "AttGuid"), ("vehConfigInMsg", "VehicleConfig"), ("rwParamsInMsg", "RWArrayConfig"),
           ("rwSpeedsInMsg", "RWSpeed"))


class OwnLawError(RuntimeError):
    """The spacecraft has no controller that a law of the user can stand for."""


def with_own_law(capture: FswCapture) -> FswCapture:
    """``capture`` with the user's law in the place of its controller."""
    replaced = [m for m in capture.modules if m.python_name in REPLACED]
    torque = [m for m in replaced if any(out["message_type"] == _TORQUE for out in m.outputs)]
    links = {name: _link(replaced, capture, message_type) for name, message_type in _INPUTS}
    if len(torque) != 1 or links["guidInMsg"] is None or links["vehConfigInMsg"] is None:
        raise OwnLawError(f"{capture.spacecraft} has no controller that your own law can stand for: it needs a "
                          "pointing mode other than spin-stabilised and momentum bias")
    if links["rwParamsInMsg"] is None or links["rwSpeedsInMsg"] is None:
        links["rwParamsInMsg"] = links["rwSpeedsInMsg"] = None
    last = torque[0]
    out = next(o["field"] for o in last.outputs if o["message_type"] == _TORQUE)
    own = ModuleInstance(
        f"{capture.spacecraft}_{MODULE}", MODULE, MODULE, last.module_id,
        [Param("stepTime", "double", "", "s", "from one step to the next", capture.rate_ns * 1.0e-9)],
        [InputLink(name, message_type, *((links[name].kind, links[name].ref) if links[name] else ("unlinked", "")))
         for name, message_type in _INPUTS],
        [{"field": "cmdTorqueOutMsg", "message_type": _TORQUE}])
    renamed = {f"{last.name}.{out}": f"{MODULE}.cmdTorqueOutMsg"}
    gone = {m.name for m in replaced}

    def moved(link: InputLink) -> InputLink:
        if link.kind != "module":
            return link
        ref = renamed.get(link.ref, link.ref)
        if ref.split(".")[0] in gone:
            raise OwnLawError(f"{capture.spacecraft}: another module reads {link.ref}, which your own law does not give")
        return replace(link, ref=ref)

    def port(p):
        # A port keeps its name, which the simulation knows. Nothing writes the output of a module that is gone.
        producer = renamed.get(p.producer, p.producer)
        return replace(p, producer="" if producer.split(".")[0] in gone else producer)

    modules = [own if m is last else replace(m, inputs=[moved(link) for link in m.inputs])
               for m in capture.modules if m is last or m not in replaced]
    return replace(capture, modules=modules, outputs=[port(p) for p in capture.outputs],
                   telemetry=[port(p) for p in capture.telemetry])


def _link(replaced: list[ModuleInstance], capture: FswCapture, message_type: str) -> InputLink | None:
    """Where the modules replaced read ``message_type`` from; for the
    wheels, else, where another module does."""
    others = capture.modules if message_type in ("RWArrayConfig", "RWSpeed") else []
    names = {m.name for m in replaced}
    for module in [*replaced, *others]:
        for link in module.inputs:
            if link.message_type == message_type and link.kind != "unlinked" and link.ref.split(".")[0] not in names:
                return link
    return None


def law_part(capture: FswCapture) -> dict[str, str]:
    """The flight software around the user's ``control_law.c``, as text by
    export-relative path; the C files among them are its sources."""
    from .generate import flight_software_part

    return flight_software_part(with_own_law(capture))
