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

"""``ground-link``: the packets of a scenario's ground link and the files
for a ground tool; and ``--ground-link`` of the commands that run one."""

from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from ..schema import ScenarioValidationError, load_scenario


def cmd_ground_link(args: argparse.Namespace) -> int:
    """List the packets of a run, or write the files for the ground tool."""
    from ..ground_link.description import descriptions_of
    from ..ground_link.files import command_lines, packet_lines, write_files

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    base_dir = str(args.scenario.resolve().parent)
    try:
        if args.action == "files":
            for path in write_files(scenario, args.out, args.ground_link, base_dir, dict(args.sil), args.tool):
                print(f"Wrote {path}")
            return 0
        for description in descriptions_of(scenario, base_dir, dict(args.sil)):
            print(f"Ground link of {description.spacecraft}: {len(description.packets)} kinds of packet, description "
                  f"{description.identifier:08X}")
            if description.left_out:
                print(f"NOTE: no packets of the flight software's ports: {description.left_out}")
            for packet in description.packets:
                print("\n".join(packet_lines(packet)))
            print("\n".join(command_lines(description)))
    except ImportError as exc:
        print(f"ERROR: Basilisk is not installed/built ({exc}) -- see SpaceMissionStudio/README.md", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 -- any failure of the build with its message, as pipeline does
        print(f"ERROR: could not describe the ground link: {exc}", file=sys.stderr)
        return 3
    return 0


def link_arg(text: str):
    """``tcp:PORT`` or ``udp:PORT``."""
    from ..ground_link.session import settings_from

    try:
        return settings_from(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def _wait_arg(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = -1.0
    if not 0.0 <= value < float("inf"):
        raise argparse.ArgumentTypeError(f"{text!r} is not a time of 0 s or more")
    return value


def add_link_arguments(parser: argparse.ArgumentParser, records: str) -> None:
    """The options for the ground link of a command that runs a scenario. ``records``: where commands are recorded."""
    parser.add_argument("--ground-link", type=link_arg, metavar="tcp:PORT|udp:PORT", default=None,
                        help="send the run's telemetry to a ground tool on this computer as CCSDS packets ('ground-link "
                             "files' writes their description). tcp: the tool connects to PORT; udp: the packets go to "
                             "PORT. Each other spacecraft has the next port")
    parser.add_argument("--ground-commands", action="store_true",
                        help="the ground tool may send commands. Each one is recorded in ground_commands_<spacecraft>.txt "
                             f"in {records} (over udp, '--ground-link udp:PORT:PORT' gives the port for them)")
    parser.add_argument("--repeat-commands", action="append", metavar="[SPACECRAFT=]FILE", default=[],
                        help="repeat the commands of a record at their steps: the run is then the same as the recorded one. "
                             "The cfs_messages.txt of a run with cFS is such a record too, and needs no cFS. Repeat the option for each spacecraft with a record")
    parser.add_argument("--ground-link-wait", type=_wait_arg, metavar="SECONDS", default=60.0,
                        help="how long the run waits before its first step for the ground tool to connect (tcp; default "
                             "60; 0: start at once)")


@contextlib.contextmanager
def session_of(args: argparse.Namespace, scenario, record_dir):
    """The run's ground link as ``args`` ask for it, or None. Prints what it
    did after the run. ``record_dir``: where commands are recorded."""
    settings = _settings(args, scenario, record_dir)
    if settings is None:
        yield None
        return
    from ..ground_link.session import ADDRESS, GroundLinkSession

    def waiting(spacecraft: str, port: int) -> None:
        print(f"Waiting for the ground tool of {spacecraft} on {ADDRESS}, port {port} (at most "
              f"{settings.wait_s:g} s)...", flush=True)

    with GroundLinkSession(settings, on_waiting=waiting) as session:
        yield session
    print("\n".join(session.summary_lines()))


def _settings(args: argparse.Namespace, scenario, record_dir):
    """The ``LinkSettings`` of ``args``, or None for a run without a link."""
    from dataclasses import replace

    from ..ground_link.session import GroundLinkError, LinkSettings

    if args.ground_commands and args.ground_link is None:
        raise GroundLinkError("--ground-commands needs --ground-link")
    if args.ground_commands and record_dir is None:
        raise GroundLinkError("--ground-commands needs --trace-dir, the folder for the record of the commands")
    from .cfs import cfs_records

    own = [text for text in args.repeat_commands if not cfs_records([text])]
    if args.ground_link is None and not own:
        return None
    repeat = tuple(_record(text, scenario) for text in own)
    if record_dir is not None:
        Path(record_dir).mkdir(parents=True, exist_ok=True)
    try:
        return replace(args.ground_link or LinkSettings(None, repeat=repeat), wait_s=args.ground_link_wait,
                       commands=args.ground_commands, record_dir=str(record_dir) if record_dir is not None else None,
                       repeat=repeat)
    except ValueError as exc:
        raise GroundLinkError(str(exc)) from None


def _record(text: str, scenario) -> tuple[str, str]:
    """The spacecraft and the record of one ``--repeat-commands``."""
    from ..ground_link.session import GroundLinkError

    names = [spacecraft.name for spacecraft in scenario.spacecraft]
    name, separator, file = text.partition("=")
    if not separator or name not in names:
        if len(names) != 1:
            raise GroundLinkError(f"--repeat-commands {text}: say for which spacecraft, as {names[0]}=FILE")
        name, file = names[0], text
    try:
        return name, Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise GroundLinkError(f"the record {file} cannot be read: {exc}") from None


def add_ground_link_command(subparsers, program_arg) -> None:
    """``ground-link files`` and ``ground-link describe``; ``program_arg`` reads ``SPACECRAFT=PROGRAM``."""
    parser = subparsers.add_parser("ground-link", help="the telemetry packets of a run for a ground tool: list them, or "
                                                       "write their XTCE file ('run --ground-link' sends them)")
    actions = parser.add_subparsers(dest="action", required=True)
    describe = actions.add_parser("describe", help="list the packets of a scenario, their values, units and limits")
    describe.add_argument("scenario", type=Path)
    files = actions.add_parser("files", help="write a folder for each spacecraft with its XTCE 1.2 file and a page of text")
    files.add_argument("scenario", type=Path)
    files.add_argument("--out", type=Path, metavar="FOLDER", default=Path("ground_link"),
                       help="where to write them (default: ground_link)")
    files.add_argument("--ground-link", type=link_arg, metavar="tcp:PORT|udp:PORT", default=None,
                       help="the transport and the port that the run will have, for the page of text (default: tcp:10015)")
    files.add_argument("--tool", metavar="NAME", default=None,
                       help="also write the files of a ground tool into a folder with its name: yamcs, ait (telemetry only), "
                            "or the tool of a plugin")
    for action in (describe, files):
        action.add_argument("--sil", action="append", type=program_arg, metavar="SPACECRAFT=PROGRAM", default=[],
                            help="for a run of 'sil' with this program: starts it, asks which commands it takes, and ends "
                                 "it. Repeat the option for each other program")
        action.set_defaults(func=cmd_ground_link)
