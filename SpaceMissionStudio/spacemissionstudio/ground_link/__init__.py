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

"""The ground link: a run's telemetry as CCSDS space packets, and its
description for a ground tool as an XTCE file (docs/ground-link/).

* :mod:`.description`: the packets of a run, the one source that the XTCE
  file and the link's tables in C++ come from.
* :mod:`.xtce`: ``ground_link.xtce.xml``.
* :mod:`.extension`: the modules in C++ that make the packets in a run.

The link knows no ground tool: any tool that reads CCSDS packets and XTCE
1.2 can use it (decisions GL-1 to GL-20)."""
