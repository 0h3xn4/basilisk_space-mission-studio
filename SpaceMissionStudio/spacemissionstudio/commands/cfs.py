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

"""``cfs``: NASA cFS before and during a run; and ``--cfs`` of the commands
that run a scenario."""

from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from ..cfs import messages
from ..schema import ScenarioValidationError, load_scenario


def cmd_cfs(args: argparse.Namespace) -> int:
    """Test the connection, list what a run has for cFS, or send one command."""
    from ..cfs import describe
    from ..cfs.errors import CfsError

    try:
        if args.action == "status":
            found = describe.status(args.cfs)
            print(found.text())
            return 0 if found.connected else 3
        if args.action == "start-plan":
            describe.start_plan(args.cfs)
            print("Sent. The events of SC in the run say whether it started")
            return 0
        if args.action == "send":
            describe.send(args.command, args.arguments, args.cfs, args.command_base)
            print("Sent. The run shows the result as an event" if ":" not in args.command else "Sent")
            return 0
        scenario = load_scenario(args.scenario)
        if args.action == "files":
            from ..cfs.files import STEPS_NAME, write_files

            written = write_files(scenario, args.out, args.spacecraft, str(args.scenario.resolve().parent), args.sil, _plan(args))
            print("\n".join(f"written: {path}" for path in written))
            print(f"{STEPS_NAME} has the steps.")
            return 0
        print("\n".join(describe.lines(describe.describe(scenario, args.spacecraft, str(args.scenario.resolve().parent),
                                                            args.sil))))
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    except CfsError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 -- any failure of the build with its message, as pipeline does
        print(f"ERROR: could not describe the link to cFS: {exc}", file=sys.stderr)
        return 3
    return 0


def _plan(args: argparse.Namespace):
    from ..cfs.errors import CfsError
    from ..operations.plan import Plan

    if args.plan is None:
        return None
    try:
        return Plan.load(args.plan)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise CfsError(f"{args.plan} is not a plan of 'plan schedule': {exc}") from None


def link_arg(text: str):
    """``127.0.0.1:COMMAND_PORT:TELEMETRY_PORT``."""
    from ..cfs.session import link_from

    try:
        return link_from(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _id_arg(text: str) -> int:
    try:
        return int(text, 16)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a message ID, such as 0x0A12") from None


def _add_address(parser: argparse.ArgumentParser, text: str) -> None:
    parser.add_argument("--cfs", type=link_arg, metavar="127.0.0.1:1234:2234", default=None, help=text)


def add_cfs_arguments(parser: argparse.ArgumentParser, records: str) -> None:
    """The options for cFS of a command that runs a scenario. ``records``: the folder for its messages."""
    _add_address(parser, "the run is on the Software Bus of the NASA cFS that you have started on this computer: the ports of "
                         "CI_LAB and TO_LAB. The run then takes as long as its simulated time. It writes its messages into "
                         f"cfs_messages.txt in {records}, and --repeat-commands repeats the run with them, without cFS")
    parser.add_argument("--cfs-spacecraft", metavar="NAME", default=None,
                        help="whose flight software is on the bus (default: the only spacecraft)")
    parser.add_argument("--cfs-copy", type=int, metavar="PORT", default=None,
                        help="send a copy of each message of cFS and of the run to this port, for a ground tool")
    parser.add_argument("--cfs-lockstep", type=_id_arg, metavar="ID", default=None,
                        help="do not run at real time: each step waits until cFS has sent the message with this ID, such as "
                             "0x0A12, for at most 0.5 s ('cfs describe' lists them)")
    parser.add_argument("--cfs-plan", action="store_true",
                        help="the app SC of cFS loads the stored commands of the plan, which 'cfs files --plan' wrote and the build "
                             "of cFS has, and starts them with the run")


@contextlib.contextmanager
def cfs_session_of(args: argparse.Namespace, scenario, record_dir, spacecraft: str | None = None):
    """The run's link to cFS as ``args`` ask for it, or None. Prints what it did after the run. ``record_dir``: the
    folder for its messages, or None. ``spacecraft``: whose flight software it is when ``args`` do not say so."""
    from dataclasses import replace

    from ..cfs.errors import CfsError

    records = cfs_records(args.repeat_commands)
    if records and (args.cfs is not None or len(records) > 1):
        raise CfsError("a run has a cFS or repeats the record of one, and of one spacecraft only")
    if args.cfs is None and (args.cfs_spacecraft or args.cfs_copy or args.cfs_lockstep or args.cfs_plan):
        raise CfsError("--cfs-spacecraft, --cfs-copy, --cfs-lockstep and --cfs-plan need --cfs")
    if args.cfs is None and not records:
        yield None
        return
    from ..cfs.session import CfsLink, CfsSession

    try:
        link = CfsLink(repeat=records[0], record_dir=record_dir) if records else replace(
            args.cfs, record_dir=record_dir, spacecraft=args.cfs_spacecraft or spacecraft, copy_port=args.cfs_copy, wait_for=args.cfs_lockstep,
                       pace=args.cfs_lockstep is None, start_plan=args.cfs_plan)
    except ValueError as exc:
        raise CfsError(str(exc)) from None
    with CfsSession(link, scenario) as session:
        yield session
    print("\n".join(session.summary_lines()))


def cfs_records(repeat_commands: list[str]) -> list[str]:
    """Those of ``--repeat-commands [SPACECRAFT=]FILE`` that are records of a run with cFS."""
    from ..cfs.record import is_record

    return [file for text in repeat_commands for file in (text, text.partition("=")[2]) if file and is_record(file)]


def add_cfs_command(subparsers) -> None:
    """``cfs status``, ``cfs describe``, ``cfs files``, ``cfs send`` and ``cfs start-plan``."""
    parser = subparsers.add_parser("cfs", help="NASA cFS, the open flight software framework: test the connection, list the "
                                               "messages and commands of a run, write its files, or send a command ('run --cfs' connects)")
    actions = parser.add_subparsers(dest="action", required=True)
    status = actions.add_parser("status", help="whether the cFS on this computer answers, its version, and how quick it is")
    describe = actions.add_parser("describe", help="list what a run of a scenario has for cFS: message IDs, parameters, modes, "
                                                   "devices and commands")
    files = actions.add_parser("files", help="write what a cFS needs for a scenario: the change of its schedule table, C headers, "
                                             "the stored commands of a plan and the mode changes as tables of its apps SC and LC, the lists of commands and parameters, and the steps")
    files.add_argument("--out", type=Path, required=True, metavar="FOLDER", help="the folder for the files")
    files.add_argument("--plan", type=Path, metavar="PLAN.json", default=None,
                       help="a plan of 'plan schedule': its command schedule becomes stored commands of the app SC")
    for action in (describe, files):
        action.add_argument("scenario", type=Path)
        action.add_argument("--spacecraft", metavar="NAME", default=None, help="which one (default: the only one)")
        action.add_argument("--sil", metavar="PROGRAM", default=None,
                            help="for a run of 'sil' with this program: starts it, asks which commands it takes, and ends it")
    send = actions.add_parser("send", help="send one command through cFS to the run that is connected")
    send.add_argument("command", metavar="COMMAND", help="a name that 'cfs describe' lists, such as SET_WHEEL_AVAILABLE, the "
                                                         "function code of a command of your own program, such as 32, or "
                                                         "MESSAGE_ID:FUNCTION_CODE of any app of cFS, such as 0x1808:0")
    send.add_argument("arguments", nargs="*", metavar="ARGUMENT",
                      help="its numbers; for MESSAGE_ID:FUNCTION_CODE its octets as hexadecimal digits")
    send.add_argument("--command-base", type=_id_arg, metavar="ID", default=messages.COMMAND_BASE,
                      help="the message ID of the run's commands, when the scenario has another one than 0x1A00")
    start = actions.add_parser("start-plan", help="the app SC of cFS loads the stored commands of the plan and starts them, during a "
                                                  "run. 'run --cfs-plan' does it with the start of the run")
    for action in (status, send, start):
        _add_address(action, "the ports of CI_LAB and TO_LAB (default: 127.0.0.1:1234:2234)")
    for action in (status, describe, files, send, start):
        action.set_defaults(func=cmd_cfs)
