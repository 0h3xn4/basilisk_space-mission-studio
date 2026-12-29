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
    from ..ground_link.files import packet_lines, write_files

    try:
        scenario = load_scenario(args.scenario)
    except ScenarioValidationError as exc:
        print(f"INVALID: {exc}", file=sys.stderr)
        return 1
    base_dir = str(args.scenario.resolve().parent)
    try:
        if args.action == "files":
            for path in write_files(scenario, args.out, args.ground_link, base_dir):
                print(f"Wrote {path}")
            return 0
        for description in descriptions_of(scenario, base_dir):
            print(f"Ground link of {description.spacecraft}: {len(description.packets)} kinds of packet, description "
                  f"{description.identifier:08X}")
            if description.left_out:
                print(f"NOTE: no packets of the flight software's ports: {description.left_out}")
            for packet in description.packets:
                print("\n".join(packet_lines(packet)))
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


def add_link_arguments(parser: argparse.ArgumentParser) -> None:
    """``--ground-link`` and ``--ground-link-wait`` of a command that runs a scenario."""
    parser.add_argument("--ground-link", type=link_arg, metavar="tcp:PORT|udp:PORT", default=None,
                        help="send the run's telemetry to a ground tool on this computer as CCSDS packets ('ground-link "
                             "files' writes their description). tcp: the tool connects to PORT; udp: the packets go to "
                             "PORT. Each other spacecraft has the next port")
    parser.add_argument("--ground-link-wait", type=_wait_arg, metavar="SECONDS", default=60.0,
                        help="how long the run waits before its first step for the ground tool to connect (tcp; default "
                             "60; 0: start at once)")


@contextlib.contextmanager
def session_of(args: argparse.Namespace):
    """The run's ground link as ``args`` ask for it, or None. Prints what it did after the run."""
    from dataclasses import replace

    if args.ground_link is None:
        yield None
        return
    from ..ground_link.session import ADDRESS, GroundLinkSession

    def waiting(spacecraft: str, port: int) -> None:
        print(f"Waiting for the ground tool of {spacecraft} on {ADDRESS}, port {port} (at most "
              f"{args.ground_link_wait:g} s)...", flush=True)

    with GroundLinkSession(replace(args.ground_link, wait_s=args.ground_link_wait), on_waiting=waiting) as session:
        yield session
    print("\n".join(session.summary_lines()))


def add_ground_link_command(subparsers) -> None:
    """``ground-link files`` and ``ground-link describe``."""
    parser = subparsers.add_parser("ground-link", help="the telemetry packets of a run for a ground tool: list them, or "
                                                       "write their XTCE file ('run --ground-link' sends them)")
    actions = parser.add_subparsers(dest="action", required=True)
    describe = actions.add_parser("describe", help="list the packets of a scenario, their values, units and limits")
    describe.add_argument("scenario", type=Path)
    describe.set_defaults(func=cmd_ground_link)
    files = actions.add_parser("files", help="write a folder for each spacecraft with its XTCE 1.2 file and a page of text")
    files.add_argument("scenario", type=Path)
    files.add_argument("--out", type=Path, metavar="FOLDER", default=Path("ground_link"),
                       help="where to write them (default: ground_link)")
    files.add_argument("--ground-link", type=link_arg, metavar="tcp:PORT|udp:PORT", default=None,
                       help="the transport and the port that the run will have, for the page of text (default: tcp:10015)")
    files.set_defaults(func=cmd_ground_link)
