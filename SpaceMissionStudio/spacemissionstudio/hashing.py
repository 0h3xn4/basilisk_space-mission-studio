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
"""The SHA-256 of a file.

One copy, where seven modules had their own (audit 2026-12 CQ-12)."""

from __future__ import annotations

import hashlib
from pathlib import Path


def file_sha256(path) -> str:
    """The SHA-256 of the file at ``path``, as hex digits, read in 1 MiB
    blocks. Raises OSError when the file cannot be read."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()
