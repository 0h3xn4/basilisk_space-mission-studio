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

"""Files for one ground tool, beside the XTCE file that any tool can read.

A writer turns the description of a run into the configuration files of a
tool, so that its user types nothing twice. It gives texts; :mod:`..files`
writes them. It starts no program and opens no connection, and the app has
no code of a ground tool (decisions GL-3 and GL-24).

A plugin adds a writer in its ``register`` function
(:meth:`~spacemissionstudio.plugins.PluginAPI.add_ground_tool_writer`). The
two of SpaceMissionStudio are made in the same way (:mod:`.yamcs`,
:mod:`.ait`).
"""

from __future__ import annotations

from ..model import GroundLinkError
from . import ait, yamcs
from .interface import REGISTERED, GroundToolWriter, RunLinks, SpacecraftLink, register

__all__ = ["GroundToolWriter", "RunLinks", "SpacecraftLink", "writer", "writers"]


def writers() -> list[GroundToolWriter]:
    """Each writer: those of SpaceMissionStudio, then those of the plugins."""
    from ... import plugins

    plugins.load()
    return list(REGISTERED.values())


def writer(key: str) -> GroundToolWriter:
    found = {candidate.key: candidate for candidate in writers()}
    if key not in found:
        raise GroundLinkError(f"there is no writer for {key!r}, only for {', '.join(found)}. A plugin can add one; any tool "
                              "that reads XTCE 1.2 needs none")
    return found[key]


register(yamcs.WRITER)
register(ait.WRITER)
