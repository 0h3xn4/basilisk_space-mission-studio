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

"""The packets that the ground link makes itself: the events of a run as they
happen, and the link's own counters.

A small detector in C++ (``cpp/ground_link/groundTelemetry.cpp``) looks at
values of the packets in each step and sends an event when one gets into its
range or out of it (:class:`~.model.Watch`). An event has the time of its
step. The list of events of the results is made after the run and finds the
time between two steps, so the two differ by up to one step."""

from __future__ import annotations

from .model import Packet, Value

EVENT_APID = 0x301
LINK_STATUS_APID = 0x302
TEXT_OCTETS = 120  # GroundTelemetry::EventTextOctets

#: The kind of an event is its place here: a new one goes to the end.
KINDS = ("NONE", "ECLIPSE", "CONTACT", "THRUSTER", "WHEEL_LIMIT", "BATTERY_LIMIT", "PROGRAM")
#: Those of an event of a flight software program (``sil.contract.SEVERITIES``).
SEVERITIES = ("debug", "info", "warning", "error")

EVENT = Packet(EVENT_APID, "EVENT", "Something happened in the run", (
    Value("kind", "|u1", None, "What happened", meanings=KINDS),
    Value("severity", "|u1", None, "How bad it is", meanings=tuple(name.upper() for name in SEVERITIES)),
    Value("state", "|u1", None, "Whether it begins or ends", meanings=("ENDS", "BEGINS")),
    Value("part", "<u2", None, "Which wheel, ground station or thruster, from 0 as in its packet"),
    Value("text", f"S{TEXT_OCTETS}", None, "The event in words"),
))
#: The values in the order of ``GroundLink::Counter``.
LINK_STATUS = Packet(LINK_STATUS_APID, "LINK_STATUS", "The counters of the ground link, before the packets of this step", (
    Value("packets_sent", "<u8", None, "Packets that went out"),
    Value("packets_not_sent", "<u8", None, "Packets that did not go out, for example while no ground tool was connected"),
    Value("commands_accepted", "<u8", None, "Commands that acted"),
    Value("commands_refused", "<u8", None, "Commands that were refused"),
))
LINK_PACKETS = (EVENT, LINK_STATUS)
