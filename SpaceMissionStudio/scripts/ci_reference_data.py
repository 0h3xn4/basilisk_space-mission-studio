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
"""CI's reference data from this repository's Actions cache (decision CI-9).

On 2026-12-25 two test jobs stopped before any test: raw.githubusercontent.com
answered HTTP 503 and naif.jpl.nasa.gov did not answer, while every job
downloaded the same files again. The action
``.github/actions/sms-reference-data`` therefore restores the files from
the Actions cache first. This script serves it::

    python scripts/ci_reference_data.py paths    # the folders to cache, as step outputs
    python scripts/ci_reference_data.py verify   # check the restored files

``verify`` checks each restored file against its SHA-256 and deletes a
file that does not match, so the download that follows fetches it
again. The checksums come from Basilisk's registry, from
:data:`spacemissionstudio.engine.kernels.KNOWN_SHA256` for the four NAIF
kernels, and from the manifests that the Earth orientation and small-body
commands write when they install a file. A file with no recorded
checksum is kept, as the commands themselves keep it.

``paths`` and ``verify`` need the installed tool and Basilisk.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

_MANIFEST = "manifest.json"


def file_digest(path: Path, algorithm: str = "sha256") -> str:
    """The hex digest of the file at ``path``, read in 1 MiB blocks."""
    digest = hashlib.new(algorithm)
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def check_files(entries: Iterable[tuple[Path, str | None]]) -> tuple[list[Path], list[Path], list[Path]]:
    """Check each ``(path, expected)`` pair; ``expected`` is a hex digest,
    optionally with pooch's ``algorithm:`` prefix, or None when no checksum
    is recorded. Delete each file whose digest differs.

    Returns:
        The files kept, the files deleted, and the files missing.
    """
    kept, deleted, missing = [], [], []
    for path, expected in entries:
        if not path.is_file():
            missing.append(path)
            continue
        if expected:
            algorithm, _, digest = expected.rpartition(":")
            if file_digest(path, algorithm or "sha256") != digest.lower():
                path.unlink()
                deleted.append(path)
                continue
        kept.append(path)
    return kept, deleted, missing


def manifest_entries(directory: Path) -> list[tuple[Path, str | None]]:
    """``(path, sha256)`` of each file a ``manifest.json`` in ``directory``
    lists (the Earth orientation and small-body commands write one)."""
    try:
        entries = json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    pairs = []
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict) and entry.get("path"):
            pairs.append((Path(entry["path"]), entry.get("sha256")))
    return pairs


def _support_data_entries() -> list[tuple[Path, str | None]]:
    """Basilisk's support-data files that the tool fetches, with their
    checksums (Basilisk's registry, else the known NAIF ones)."""
    from Basilisk.utilities.supportDataTools import dataFetcher

    from spacemissionstudio.engine import kernels, small_bodies

    files = list(kernels.ALL_SUPPORT_DATA_FILES) + [small_bodies.shape_data_file(small_bodies.EROS)]
    root = Path(dataFetcher.POOCH.abspath)
    entries = []
    for data_file in files:
        rel = dataFetcher.relpath(data_file)
        expected = dataFetcher.POOCH.registry.get(rel) or kernels.KNOWN_SHA256.get(data_file.value)
        entries.append((root / rel, expected))
    return entries


def folders() -> dict[str, Path]:
    """The folders the action caches: Basilisk's support-data cache and the
    tool's Earth orientation and small-body folders."""
    from Basilisk.utilities.supportDataTools import dataFetcher

    from spacemissionstudio.engine import earth_orientation, small_bodies

    return {"support_data": Path(dataFetcher.POOCH.abspath), "earth_orientation": earth_orientation.DEFAULT_DIR,
            "small_bodies": small_bodies.DEFAULT_DIR}


def _paths() -> int:
    lines = [f"{name}={path}" for name, path in folders().items()]
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as stream:
            stream.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


def _verify() -> int:
    places = folders()
    entries = (_support_data_entries() + manifest_entries(places["earth_orientation"])
               + manifest_entries(places["small_bodies"]))
    kept, deleted, missing = check_files(entries)
    for path in deleted:
        print(f"::warning::{path} did not match its SHA-256 and was deleted; it is downloaded again")
    print(f"{len(kept)} cached files match their checksums (or have none recorded), "
          f"{len(deleted)} deleted, {len(missing)} not in the cache")
    for path in missing:
        print(f"  not in the cache: {path}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run ``paths`` or ``verify``; return the exit status."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("paths", "verify"))
    args = parser.parse_args(argv)
    return _paths() if args.command == "paths" else _verify()


if __name__ == "__main__":
    sys.exit(main())
