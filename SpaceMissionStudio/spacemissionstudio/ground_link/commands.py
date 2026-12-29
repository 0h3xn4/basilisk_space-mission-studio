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

"""The commands that a ground tool can send to a run, and what they act on.

A command packet (APID :data:`COMMAND_APID`) is the 6-byte primary header,
the 32-bit identifier of the description, the 16-bit code of the command and
its arguments, big-endian: a 64-bit float, or one byte for a choice. The
module in C++ (``cpp/ground_link/groundCommands.cpp``) takes the commands
first in each step, checks them, records them and answers each one with a
packet ``COMMAND_ANSWER``.

A command acts through a message that a module of Basilisk already reads, and
only in a run that takes commands: another run has none of the messages, so
it is the run it always was.
"""

from __future__ import annotations

from ..fsw_export.packets import flat_name
from ..schema.ground_link import GroundLinkConfig
from . import extension
from .model import Argument, CommandType, GroundLinkError, Packet, Value

COMMAND_APID = 0x400
ANSWER_APID = 0x300
#: What a command does, in the order of ``CommandState::Effect``.
EFFECTS = ("nothing", "wheel", "device", "program")
#: Why a command is refused, in the order of ``sms::link::Refusal``. A new one goes to the end.
REASONS = ("NONE", "NOT_A_COMMAND", "UNKNOWN_COMMAND", "WRONG_LENGTH", "OUT_OF_RANGE", "OTHER_DESCRIPTION",
           "REFUSED_BY_THE_PROGRAM", "COMMANDS_OFF")
_ARGUMENTS_OF_PROGRAMS = 255  # one byte tells which argument is bad


def answer_packet(commands: tuple[CommandType, ...]) -> Packet:
    """``COMMAND_ANSWER`` of a run with these commands."""
    return Packet(ANSWER_APID, "COMMAND_ANSWER", "The answer to a command, in the step that took it", (
        Value("command", "<u2", None, "Which command", meanings=("NONE", *(command.name for command in commands))),
        Value("sequence_count", "<u2", None, "The sequence count of the command's packet"),
        Value("refused_because", "|u1", None, "NONE: accepted, and in force in this step", meanings=REASONS),
        Value("bad_argument", "|u1", None, "Which argument is out of range, from 1; 0: none"),
        Value("accepted", "<u4", None, "Commands accepted so far"),
        Value("refused", "<u4", None, "Commands refused so far"),
    ))


def commands_of(service, spacecraft: str, program=None, config: GroundLinkConfig | None = None) -> tuple[CommandType, ...]:
    """What ``spacecraft`` can be told in the run that ``service`` has built.
    ``program`` has the commands that its flight software program declares
    (``sil.contract.CommandSpec``); None: no program flies. ``config`` says
    what the numbers of these are."""
    found = [CommandType("LINK_TEST", "Does nothing. Its answer shows that the link works", "nothing")]
    state = Argument("STATE", "OFF or ON", choices=("OFF", "ON"))
    effector = service.spacecraft_handles[spacecraft].rw_state_effector
    if program is None and effector is not None and wheel_modules(service, spacecraft):
        wheels = tuple(f"WHEEL_{i}" for i in range(len(effector.rwOutMsgs)))
        found.append(CommandType("SET_WHEEL_AVAILABLE", "Tells the flight software whether it may use a wheel", "wheel", (
            Argument("WHEEL", "Which wheel, from 0 as in the packet WHEELS", choices=wheels),
            Argument("AVAILABLE", "NO or YES", choices=("NO", "YES")))))
    names = _distinct([flat_name(name).upper() for name, _node, _power_w in devices(service, spacecraft)])
    if names:
        found.append(CommandType("SET_DEVICE_POWER", "Switches an instrument or the transmitter off or on", "device", (
            Argument("DEVICE", "Which device", choices=names), state)))
    table = _table(config, program, spacecraft) if config is not None and program is not None else {}
    for spec in program or ():
        found.append(CommandType(_distinct([*(c.name for c in found), flat_name(spec.name)])[-1],
                                 spec.description or "A command of the flight software program", "program",
                                 table.get(spec.name) or tuple(Argument(f"ARGUMENT_{i}", "A number")
                                                               for i in range(1, spec.arguments + 1)), spec.name))
    return tuple(found)


def _table(config: GroundLinkConfig, program, spacecraft: str) -> dict[str, tuple[Argument, ...]]:
    """The arguments of each command that the scenario describes. It must fit what the program declares: else a
    ground tool would show a number under a wrong name."""
    declared, table = {spec.name: spec.arguments for spec in program}, {}
    for entry in config.commands:
        where = f"{spacecraft}: ground_link.commands describes {entry.command}"
        if entry.command not in declared:
            raise GroundLinkError(f"{where}, which the flight software program does not take. It takes "
                                  f"{', '.join(declared) or 'no commands'}")
        if len(entry.arguments) != declared[entry.command]:
            raise GroundLinkError(f"{where} with {len(entry.arguments)} argument(s), but the program takes "
                                  f"{declared[entry.command]}")
        table[entry.command] = tuple(
            Argument(argument.name, "A number", argument.unit or None,
                     *(float(bound) if bound is not None else free for bound, free in (
                         (argument.minimum, Argument.lowest), (argument.maximum, Argument.highest))))
            for argument in entry.arguments)
    return table


def _distinct(names: list[str]) -> tuple[str, ...]:
    """``names``, where one that was there already gets a number."""
    found: list[str] = []
    for name in names:
        number, own = 2, name
        while own in found:
            own, number = f"{name}_{number}", number + 1
        found.append(own)
    return tuple(found)


def wheel_modules(service, spacecraft: str) -> list:
    """The flight software modules of ``spacecraft`` that read which wheels they may use."""
    owners = sorted(service.spacecraft_handles, key=len, reverse=True)  # "sat-1_b" before "sat-1"
    models = [model for task in service.scSim.TaskList for model in task.TaskModels]
    return [model for model in models if hasattr(model, "rwAvailInMsg")
            and next((name for name in owners if str(model.ModelTag).startswith(name)), None) == spacecraft]


def devices(service, spacecraft: str) -> list[tuple[str, object, float]]:
    """Each instrument and the transmitter: its name, its data node, and its
    power [W] when that is a load of its own that does not change. Without
    those that a flown plan switches."""
    handle = service.spacecraft_handles[spacecraft]
    config = next(sc for sc in service.scenario.spacecraft if sc.name == spacecraft).data_handling
    if handle.data_handling is None or config is None:
        return []
    planned = handle.plan_executor.device_msgs if handle.plan_executor is not None else {}
    nodes = {str(node.ModelTag): node for node in handle.data_handling.keep_alive}
    found = [(instrument.name, nodes[f"{spacecraft}Instrument_{instrument.name}"], float(instrument.power_w))
             for instrument in config.instruments]
    if f"{spacecraft}Transmitter" in nodes:  # its load follows what it sends (engine.data_handling)
        found.append(("transmitter", nodes[f"{spacecraft}Transmitter"], 0.0))
    return [device for device in found if device[0] not in planned]


def state_of(description):
    """The ``CommandState`` of a run: the commands of ``description``."""
    state = extension.extension().CommandState(COMMAND_APID, ANSWER_APID, description.identifier)
    for code, command in enumerate(description.commands, start=1):
        state.addCommand(code, command.record_name, EFFECTS.index(command.effect))
        for argument in command.arguments:
            state.addArgument(argument.octets, *argument.bounds)
    return state


def connect(service, spacecraft: str, module, task: str, with_wheels: bool) -> list:
    """The messages of ``module`` (``GroundCommands``) into the modules that
    a command acts on. Returns what must live as long as the run."""
    import Basilisk  # noqa: F401 -- the package before its parts (K44-18)
    from Basilisk.architecture import messaging
    from Basilisk.simulation import simplePowerSink

    from ..engine.data_handling import PRIORITY_SINKS

    if with_wheels:
        for model in wheel_modules(service, spacecraft):
            model.rwAvailInMsg.subscribeTo(module.rwAvailOutMsg)
    kept = []
    handle = service.spacecraft_handles[spacecraft]
    for index, (name, node, power_w) in enumerate(devices(service, spacecraft)):
        switch = extension.extension().DeviceSwitch()
        module.addDevice(switch)
        node.nodeStatusInMsg.subscribeTo(switch.cmdOutMsg)
        kept.append(switch)
        if name != "transmitter":  # the ledger then reads the rate instead of assuming it
            reader = messaging.DataNodeUsageMsgReader()
            reader.subscribeTo(node.nodeDataOutMsg)
            handle.data_handling.ledger.switchedInMsgs[_instrument_index(service, spacecraft, name)] = reader
        if power_w > 0.0 and handle.battery_module is not None:
            # The instruments' load is one sink with their sum. This one gives the power back while the device is
            # off, and adds exactly 0 while it is on: a run without a command has the same bits.
            back = simplePowerSink.SimplePowerSink()
            back.ModelTag = f"{spacecraft}GroundCommandPower_{index}"
            back.nodePowerOut = power_w  # [W]
            back.nodeStatusInMsg.subscribeTo(switch.offOutMsg)
            service.scSim.AddModelToTask(task, back, PRIORITY_SINKS)
            handle.battery_module.addPowerNodeToModel(back.nodePowerOutMsg)
            kept.append(back)
    return kept


def _instrument_index(service, spacecraft: str, name: str) -> int:
    return service.spacecraft_handles[spacecraft].data_handling.instrument_names.index(name)


class ProgramCommands:
    """The commands for a flight software program and its events, between the
    link and the bridge of a SIL run (``sil.bridge``). The step and the
    record of a command are fixed in C++ before Python sees it (decision
    GL-11: the one exception to NP-1)."""

    def __init__(self, module, link):
        self._module, self._link, self._seen = module, link, 0

    def send(self, session, time_ns: int, plan) -> None:
        """The commands of this step to the program, before the step."""
        while line := self._module.nextForProgram():
            _, name, _, *numbers = line.split()
            self._module.answerProgram(plan.send_one(session, time_ns, name, [float(number) for number in numbers]))

    def report(self, session) -> None:
        """The events of the program since the last step to the ground tool."""
        from .events import SEVERITIES

        for event in session.events[self._seen:]:
            self._link.addProgramEvent(SEVERITIES.index(event.severity), f"{event.name}: {event.text}" if event.text
                                       else event.name)
        self._seen = len(session.events)
