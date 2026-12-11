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
"""The shards of the test suite (``pytest --shard K/N``, decision CI-3):
CI splits the suite over runners, and the N shards together run each
test once."""
import zlib


def shard_of(nodeid: str, count: int) -> int:
    """The shard (1 to ``count``) that runs the test ``nodeid``: its node
    ID's CRC-32 modulo ``count``, plus 1."""
    return zlib.crc32(nodeid.encode("utf-8")) % count + 1
