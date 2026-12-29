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

"""What a writer for a ground tool gets, what it is, and which there are
(:mod:`..writers`)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from ..model import Description


@dataclass(frozen=True)
class SpacecraftLink:
    """The link of one spacecraft in the run."""

    description: Description
    xtce: str  # the text of its XTCE file
    name: str  # its name in a path: letters, digits, "-" and "_"
    port: int  # TCP: the run listens there; UDP: the ground tool does
    command_port: int | None  # UDP: the run listens there for commands; None: TCP, or no commands


@dataclass(frozen=True)
class RunLinks:
    """What a writer gets."""

    scenario: str
    address: str  # of the computer of the run
    transport: str  # "tcp" or "udp"
    spacecraft: tuple[SpacecraftLink, ...]
    folder: Path  # where the files will be, a full path


@dataclass(frozen=True)
class GroundToolWriter:
    key: str  # what the command line calls it: lower case letters, digits and "_"
    label: str  # the tool's own name
    transports: tuple[str, ...]  # what the tool can use, the best first
    commands: bool  # whether the tool can send the commands of a run
    write: Callable[[RunLinks], dict[str, str]]  # path in the folder, with "/" -> text
    next_steps: Callable[[RunLinks], str]  # what the user does with the files


REGISTERED: dict[str, GroundToolWriter] = {}  # by their keys


def register(writer: GroundToolWriter) -> None:
    if writer.key in REGISTERED:
        raise ValueError(f"there is a writer {writer.key!r} already")
    REGISTERED[writer.key] = writer


def unregister(key: str) -> None:
    REGISTERED.pop(key, None)
