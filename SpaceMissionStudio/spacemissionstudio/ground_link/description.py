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

"""What a run's ground link sends: its packets, field by field, with the
limits a ground tool alarms on.

:func:`describe` reads a built simulation, so a packet exists only when the
run has its part, and gives with the :class:`Description` the place of each
value in the simulation's memory. The XTCE file (:mod:`.xtce`) and the
tables of the link in C++ both come from this one object.
:func:`description_of` does the same for a scenario, with a simulation
built for it alone.

A packet (layout :data:`~.model.VERSION`) is the 6-byte primary header, the time as
a CCSDS unsegmented time code with its preamble (1 + 7 bytes, TAI from
1958), the simulation time (unsigned 64-bit count of nanoseconds), one byte
that is 1 once every message behind the packet has been written, and then
each value, big-endian and without padding.

* From :data:`~spacemissionstudio.fsw_export.packets.FIRST_APID`: one packet
  for each port of the flight software, as in the export's ``icd.xtce.xml``
  (decision GL-21), when the export can take this flight software.
* From :data:`STATE_APID`: the state of the spacecraft and its parts, with
  only the parts that exist (:data:`STATE_PACKETS`).
* From ``0x300``: the answers to commands (:mod:`.commands`), the events of
  the run and the counters of the link (:mod:`.events`), which the link makes
  itself.

The values are those of Basilisk's messages at the end of the step, in the
units of the messages: SI units, joules and bits. A model that runs before
the spacecraft moves in a step (the sunlight, the battery's net power, the
wheels' torque) has the value for the step's start; the results give such a
value the time of the start (audit SIM-06), the packet has the time of its
step.

A quaternion is ``q1`` to ``q4`` as Markley and Crassidis write it: the
vector part first, the scalar last (decision GL-29). Basilisk's messages
have the scalar first.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import replace

from ..config import registry
from ..fsw_export.packets import FIRST_APID, PacketField, flat_name
from . import events
from .commands import answer_packet, commands_of
from ..schema.ground_link import GroundLinkConfig
from .model import Described, Description, GroundLinkError, Limits, Packet, Place, Value, Watch

STATE_APID = 0x200
WARNING_FRACTION = "ground_link.warning_fraction"
#: The fields of Basilisk's messages that are a quaternion.
QUATERNIONS = ("qInrtl2Case",)


def description_of(scenario, spacecraft: str, model_base_dir: str | None = None) -> Description:
    """The packets of ``spacecraft`` in a run of ``scenario``."""
    return describe(built(scenario, model_base_dir), spacecraft).description


def descriptions_of(scenario, model_base_dir: str | None = None, programs: dict[str, str] | None = None) -> list[Description]:
    """The packets of each spacecraft in a run of ``scenario``. ``programs``
    has the flight software program of a spacecraft in a SIL run: it is
    started, asked which commands it takes, and ended."""
    service = built(scenario, model_base_dir, programs)
    bridges = service.sil_bridges
    return [describe(service, spacecraft, bridges[spacecraft].declared if spacecraft in bridges else None).description
            for spacecraft in service.spacecraft_handles]


def _built_with(scenario, model_base_dir: str | None, programs: dict[str, str]):
    from ..sil.runner import OtherProgram, SilLoop, SilOptions

    (first, binary), *others = programs.items()
    loop = SilLoop(copy.deepcopy(scenario), first, SilOptions(binary, others=tuple(OtherProgram(*other) for other in others)))
    service = loop.service(model_base_dir=model_base_dir)
    service.build(initialize=False)
    loop.built(service)
    loop.ask_programs()
    service.sil_bridges = loop.bridges
    return service


def built(scenario, model_base_dir: str | None = None, programs: dict[str, str] | None = None):
    """The service of a run of ``scenario``, built and not initialised; ``programs`` as in :func:`descriptions_of`."""
    from ..engine.service import SimulationService

    if programs:
        return _built_with(scenario, model_base_dir, programs)

    service = SimulationService(copy.deepcopy(scenario), model_base_dir=model_base_dir)
    service.build(initialize=False)
    return service


def describe(service, spacecraft: str, program=None) -> Described:
    """The packets and commands of ``spacecraft`` in the run that ``service``
    has built, and where the values are. ``program``: as in
    :func:`~.commands.commands_of`."""
    found = _Collector()
    left_out = _add_ports(found, service, spacecraft)
    for number, add in enumerate(STATE_PACKETS):
        add(found.packet(STATE_APID + number), service, spacecraft)
    drafts = [draft for draft in found.drafts if draft.values]
    config = next(sc for sc in service.scenario.spacecraft if sc.name == spacecraft).ground_link or GroundLinkConfig()
    intervals = _intervals(config, [draft.name for draft in drafts] + [events.LINK_STATUS.name], spacecraft)
    commands = commands_of(service, spacecraft, program, config)
    return Described(
        Description(spacecraft, service.scenario.name,
                    tuple(Packet(draft.apid, draft.name, draft.text, tuple(draft.values), intervals[draft.name])
                          for draft in drafts if draft.name in intervals)
                    + (answer_packet(commands), *(replace(packet, interval_s=intervals.get(packet.name))
                                                  for packet in events.LINK_PACKETS
                                                  if packet is events.EVENT or packet.name in intervals)),
                    left_out, commands),
        {draft.apid: tuple(draft.places) for draft in drafts if draft.name in intervals},
        tuple(watch for draft in drafts for watch in draft.watches))


def _intervals(config: GroundLinkConfig, names: list[str], spacecraft: str) -> dict[str, float]:
    """The interval [s] of each of the packets ``names`` that goes out."""
    intervals = dict.fromkeys(names, float(config.interval_s))
    for entry in config.packets:
        if entry.packet not in names:
            raise GroundLinkError(f"{spacecraft}: ground_link.packets names {entry.packet}, which this run does not have or "
                                  f"which has no interval. It has {', '.join(names)}")
        if entry.sent:
            intervals[entry.packet] = float(entry.interval_s)
        else:
            del intervals[entry.packet]
    return intervals


class _Draft:
    """A packet while its values are added."""

    def __init__(self, apid: int):
        self.apid, self.name, self.text = apid, "", ""
        self.values: list[Value] = []
        self.places: list[Place] = []
        self.watches: list[Watch] = []

    def watch(self, event: str, severity: str, part: int, begins: str, ends: str, lowest: float = -math.inf,
              highest: float = math.inf) -> None:
        """The value added last gives an ``event`` while it is from ``lowest`` to ``highest``."""
        self.watches.append(Watch(self.places[-1], self.values[-1].kind, events.KINDS.index(event),
                                  events.SEVERITIES.index(severity), part, begins, ends, lowest, highest))

    def add(self, value: Value, message, field: str, element: int = 0) -> None:
        """``value`` is ``element`` of ``field`` in Basilisk's ``message``."""
        kind, offset = _field_of(message, field)
        if kind != value.kind:
            raise TypeError(f"{self.name}: {field} is {kind}, not {value.kind}")
        self.values.append(value)
        self.places.append(Place(int(message.getPayloadAddress()) + offset + element * value.octets,
                                 int(message.getHeaderAddress())))


class _Collector:
    def __init__(self) -> None:
        self.drafts: list[_Draft] = []

    def packet(self, apid: int) -> _Draft:
        self.drafts.append(_Draft(apid))
        return self.drafts[-1]


#: The payloads with C++ members have no numpy type: the fields used here, as (kind, offset [byte]).
_CPP_PAYLOADS = {
    "DataStorageStatusMsgPayload": {"storageLevel": ("<f8", 0), "storageCapacity": ("<f8", 8),
                                    "currentNetBaud": ("<f8", 16)},
}


def _field_of(message, field: str) -> tuple[str, int]:
    """The kind of a scalar of ``field`` and its offset [byte] in the payload."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging

    payload = f"{type(message).__name__.removesuffix('_C')}Payload"
    fields = _CPP_PAYLOADS.get(payload)
    if fields is not None:
        return fields[field]
    dtype, offset = getattr(messaging, payload).__dtype__.fields[field][:2]
    return dtype.base.str, int(offset)


# ------------------------------------------------------ the flight software's ports


def _add_ports(found: _Collector, service, spacecraft: str) -> str:
    """One packet per port of the flight software; else the reason why the
    export cannot take it, which is also the link's."""
    from ..fsw_export.capture import CaptureError, check_exportable, read_graph
    from ..fsw_export.documents import payload_descriptions, payload_units
    from ..fsw_export.model import leaves

    try:
        check_exportable(service.scenario, spacecraft)
        graph = read_graph(service, spacecraft)
    except CaptureError as error:
        return str(error)
    for group in ("inputs", "outputs", "telemetry"):
        for port in getattr(graph, group):
            address, header = _port_place(graph, group, port)
            units, texts = payload_units(port.message_type), payload_descriptions(port.message_type)
            draft = found.packet(FIRST_APID + len(found.drafts))
            draft.name = port.name
            draft.text = f"{group}: {port.message_type}"
            for offset, count, kind, name in leaves(graph.message_types[port.message_type].layout):
                field = PacketField(name, kind, count, offset)
                for element, value in _port_values(field, units.get(field.top_level), texts.get(field.top_level, "")):
                    draft.values.append(value)
                    draft.places.append(Place(address + offset + element * draft.values[-1].octets, header))
    return ""


def _port_values(field: PacketField, unit: str | None, text: str) -> list[tuple[int, Value]]:
    """The values of a port's field in the order of the packet, each with
    its element of the field."""
    if field.name.split(".")[-1] not in QUATERNIONS:
        return [(element, Value(name, field.kind, unit, text)) for element, name in enumerate(field.parameters)]
    name, scalar_last = flat_name(field.name), (1, 2, 3, 0)
    return [(element, Value(f"{name}_q{number}", field.kind, unit,
                            f"{'Scalar' if number == 4 else 'Vector'} part of the quaternion q1 to q4, scalar last"
                            f"{': ' * bool(text)}{text}"))
            for number, element in enumerate(scalar_last, start=1)]


def _port_place(graph, group: str, port) -> tuple[int, int]:
    """The addresses of the payload and of the header of a port's message."""
    if group == "inputs":
        container, address, _ = graph.input_container[port.name]
        return address, int(container.headerPointer.this)
    return graph.output_sizes[port.producer][0], int(graph.output_container[port.producer].header.this)


# ------------------------------------------------------ the state of the spacecraft and its parts


def _vector(draft: _Draft, name: str, unit: str | None, text: str, message, field: str) -> None:
    for i in range(3):
        draft.add(Value(f"{name}_{i}", "<f8", unit, text), message, field, i)


def _of_kind(service, spacecraft: str, kind: str) -> list[str]:
    """The names of the actuators of ``kind``, in the scenario's order."""
    config = next(sc for sc in service.scenario.spacecraft if sc.name == spacecraft)
    return [actuator.name for actuator in config.actuators if actuator.kind == kind]


def _orbit_and_attitude(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "ORBIT_AND_ATTITUDE", "Position, velocity and attitude of the spacecraft"
    state = service.spacecraft_handles[spacecraft].sc_object.scStateOutMsg
    _vector(draft, "position", "m", "Position in the inertial frame", state, "r_BN_N")
    _vector(draft, "velocity", "m/s", "Velocity in the inertial frame", state, "v_BN_N")
    if service.scenario.simulation_mode == "full_attitude":
        _vector(draft, "attitude", None, "Attitude (MRPs) of the body relative to the inertial frame", state, "sigma_BN")
        _vector(draft, "body_rate", "rad/s", "Angular velocity of the body in the body frame", state, "omega_BN_B")


def _wheels(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "WHEELS", "Reaction wheels"
    effector = service.spacecraft_handles[spacecraft].rw_state_effector
    if effector is None:
        return
    names = _of_kind(service, spacecraft, "reaction_wheel")
    fraction = float(registry.value(WARNING_FRACTION, service.scenario))
    for i, (message, wheel) in enumerate(zip(effector.rwOutMsgs, effector.ReactionWheelData)):
        name = names[i] if i < len(names) else f"wheel {i}"
        largest = float(wheel.Omega_max)  # [rad/s] at most 0: no limit
        limits = Limits(f"the largest speed of {name}", (-largest, largest), (-fraction * largest, fraction * largest)
                        ) if largest > 0.0 else None
        # The wheels' own speed message: rwOutMsgs are written before the step moves the wheels.
        draft.add(Value(f"speed_{i}", "<f8", "rad/s", f"Speed of {name}", limits), effector.rwSpeedOutMsg, "wheelSpeeds", i)
        if limits is not None:
            for side in ({"lowest": largest}, {"highest": -largest}):
                draft.watch("WHEEL_LIMIT", "warning", i, f"{name} is at its largest speed",
                            f"{name} is below its largest speed", **side)
        draft.add(Value(f"motor_torque_{i}", "<f8", "N*m", f"Motor torque of {name} during this step"), message,
                  "u_current")


def _power(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "POWER", "Battery and solar arrays"
    handle = service.spacecraft_handles[spacecraft]
    if handle.battery_module is not None:
        battery = handle.battery_module.batPowerOutMsg
        limits = _battery_limits(service, spacecraft)
        draft.add(Value("battery_charge", "<f8", "J", "Energy in the battery", limits), battery, "storageLevel")
        if limits is None:
            draft.watch("BATTERY_LIMIT", "warning", 0, "The battery is empty", "The battery is no longer empty", highest=0.0)
        else:  # the lowest planned charge itself is allowed
            draft.watch("BATTERY_LIMIT", "warning", 0, "The battery is below its lowest planned charge",
                        "The battery is above its lowest planned charge again",
                        highest=math.nextafter(limits.critical[0], -math.inf))
        draft.add(Value("battery_capacity", "<f8", "J", "Energy in the full battery"), battery, "storageCapacity")
        draft.add(Value("net_power", "<f8", "W", "Power into the battery, less than 0 when it discharges"),
                  battery, "currentNetPower")
    for i, panel in enumerate(handle.solar_panels):
        draft.add(Value(f"array_power_{i}", "<f8", "W", f"Power of the solar array {panel.ModelTag}"),
                  panel.nodePowerOutMsg, "netPower")


def _battery_limits(service, spacecraft: str) -> Limits | None:
    """The lowest planned state of charge of the operations plan, if it has one."""
    operations = service.scenario.operations
    planned = operations.planned(spacecraft) if operations is not None else None
    if planned is None or planned.min_soc is None:
        return None
    capacity = float(service.spacecraft_handles[spacecraft].battery_module.storageCapacity)  # [J]
    return Limits("the lowest planned state of charge (operations, min_soc)", (planned.min_soc * capacity, None),
                  inclusive=True)


def _sun(draft: _Draft, service, spacecraft: str) -> None:
    from ..engine.live_view import attitude_source

    draft.name, draft.text = "SUN", "Sunlight on the spacecraft and the direction of the Sun"
    handle = service.spacecraft_handles[spacecraft]
    if handle.eclipse_out_msg is not None:
        draft.add(Value("illumination", "<f8", None, "1 in full sunlight, 0 in the umbra"), handle.eclipse_out_msg,
                  "shadowFactor")
        # Any shading, as in the list of events of the results.
        draft.watch("ECLIPSE", "info", 0, "The eclipse begins", "The eclipse ends", highest=math.nextafter(1.0, 0.0))
    attitude, from_state = attitude_source(service, handle)
    if attitude is not None and not from_state and service.sun_is_tracked:
        _vector(draft, "direction", None, "Unit vector to the Sun in the body frame", attitude, "vehSunPntBdy")


def _data_storage(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "DATA_STORAGE", "The mass memory"
    data_handling = service.spacecraft_handles[spacecraft].data_handling
    if data_handling is None or data_handling.storage is None:
        return
    message = data_handling.storage.storageUnitDataOutMsg
    capacity = float(data_handling.storage.storageCapacity)  # [bit]
    fraction = float(registry.value(WARNING_FRACTION, service.scenario))
    draft.add(Value("stored", "<f8", "bit", "Data in the memory",
                    Limits("the capacity of the memory", (None, capacity), (None, fraction * capacity))),
              message, "storageLevel")
    draft.add(Value("capacity", "<f8", "bit", "Capacity of the memory"), message, "storageCapacity")
    draft.add(Value("net_rate", "<f8", "bit/s", "Rate into the memory, less than 0 when it empties"),
              message, "currentNetBaud")


def _tanks_and_thrusters(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "TANKS_AND_THRUSTERS", "Propellant and thrusters"
    handle = service.spacecraft_handles[spacecraft]
    if handle.fuel_tank_effector is not None:
        tank = handle.fuel_tank_effector.fuelTankOutMsg
        draft.add(Value("propellant", "<f8", "kg", "Propellant in the tank", Limits("the empty tank", (0.0, None))),
                  tank, "fuelMass")
        draft.add(Value("propellant_rate", "<f8", "kg/s", "Change of the propellant in the tank"), tank, "fuelMassDot")
    if handle.thruster_effector is not None:
        names = _of_kind(service, spacecraft, "thruster")
        for i, message in enumerate(handle.thruster_effector.thrusterOutMsgs):
            name = names[i] if i < len(names) else f"thruster {i}"
            draft.add(Value(f"thrust_factor_{i}", "<f8", None, f"Part of its full thrust that {name} gives, 0 to 1"),
                      message, "thrustFactor")
            draft.add(Value(f"thrust_{i}", "<f8", "N", f"Thrust of {name}"), message, "thrustForce")
            draft.watch("THRUSTER", "info", i, f"{name} fires", f"{name} stops", lowest=math.nextafter(0.0, 1.0))


def _contacts(draft: _Draft, service, spacecraft: str) -> None:
    draft.name, draft.text = "CONTACTS", "The ground stations as the spacecraft passes them"
    messages = {station: message for (station, craft), message in service.access_messages.items() if craft == spacecraft}
    for i, (station, message) in enumerate(messages.items()):
        draft.add(Value(f"visible_{i}", "<u8", None, f"1 while {station} sees the spacecraft"), message, "hasAccess")
        draft.watch("CONTACT", "info", i, f"{station} sees the spacecraft", f"{station} no longer sees the spacecraft",
                    lowest=1.0)
        draft.add(Value(f"elevation_{i}", "<f8", "rad", f"Elevation of the spacecraft at {station}"), message, "elevation")
        draft.add(Value(f"range_{i}", "<f8", "m", f"Distance from {station} to the spacecraft"), message, "slantRange")


def _joints(draft: _Draft, service, spacecraft: str) -> None:
    from ..engine.live_view import drive_sources, joint_sources

    draft.name, draft.text = "JOINTS", "The drives of the solar arrays and the joints of arms and booms"
    handle = service.spacecraft_handles[spacecraft]
    parts = [(f"the drive of {array}", message, "theta") for array, (message, _) in drive_sources(handle).items()]
    parts += [(f"the tip drive of {array}", tip, "theta") for array, (_, tip) in drive_sources(handle).items()
              if tip is not None]
    parts += [(f"the joint of {segment}", message, field) for segment, (message, field) in joint_sources(handle).items()]
    for i, (part, message, field) in enumerate(parts):
        unit = "rad" if field == "theta" else "m"
        word = "Angle" if field == "theta" else "Extension"
        draft.add(Value(f"position_{i}", "<f8", unit, f"{word} of {part}"), message, field)
        draft.add(Value(f"rate_{i}", "<f8", f"{unit}/s", f"Rate of {part}"), message, f"{field}Dot")


#: The state packets; the place in this list gives the APID, so a new one goes to the end.
STATE_PACKETS: tuple[Callable[[_Draft, object, str], None], ...] = (
    _orbit_and_attitude, _wheels, _power, _sun, _data_storage, _tanks_and_thrusters, _contacts, _joints)
