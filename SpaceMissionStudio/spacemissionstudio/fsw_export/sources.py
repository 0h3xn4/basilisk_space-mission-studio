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

"""The vendored Basilisk sources (``basilisk_fsw_sources.zip``), checked.

``scripts/vendor_basilisk_fsw.py`` writes the zip and its manifest from
the Basilisk revision in :mod:`.catalog`. Every read here recomputes the
entry's git blob hash (``sha1(b"blob <size>\\0" + content)``, the id git
itself gives a file) and refuses a file whose hash differs from the
manifest's, so an export can only ever contain Basilisk's own bytes.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from functools import lru_cache, cache
from pathlib import Path

_HERE = Path(__file__).resolve().parent
APP_MODULES = "app_modules"  # the folder of the app's own C modules, here and in an export
ARCHIVE = _HERE / "basilisk_fsw_sources.zip"
MANIFEST = _HERE / "basilisk_fsw_sources.json"


class VendoredSourceError(RuntimeError):
    """A vendored file is missing or not Basilisk's."""


def git_blob_hash(content: bytes) -> str:
    """The id git gives a file with this content."""
    return hashlib.sha1(b"blob %d\0" % len(content) + content, usedforsecurity=False).hexdigest()


@lru_cache(maxsize=1)
def manifest() -> dict:
    return json.loads(MANIFEST.read_text())


@cache
def read(path: str) -> bytes:
    """The vendored file at ``path`` (relative to Basilisk's ``src/``, or
    ``LICENSE``), after checking it against the manifest; or a file of the
    app's own modules, in :data:`APP_MODULES`."""
    if path in app_paths():
        return (_HERE / path).read_bytes()
    expected = manifest()["files"].get(path)
    if expected is None:
        raise VendoredSourceError(f"{path} is not among the vendored Basilisk sources")
    with zipfile.ZipFile(ARCHIVE) as archive:
        try:
            content = archive.read(path)
        except KeyError:
            raise VendoredSourceError(f"{path} is listed in {MANIFEST.name} but missing from {ARCHIVE.name}") from None
    actual = git_blob_hash(content)
    if actual != expected:
        raise VendoredSourceError(f"{path} differs from Basilisk {manifest()['basilisk_revision'][:9]}: "
                                  f"git blob {actual}, expected {expected}")
    return content


def read_text(path: str) -> str:
    return read(path).decode("utf-8")


def paths() -> list[str]:
    return sorted(manifest()["files"])


@cache
def app_paths() -> tuple[str, ...]:
    """The files of the app's own C modules (``schema.flight_software.DESIGNED``)."""
    return tuple(sorted(f"{APP_MODULES}/{file.name}" for file in (_HERE / APP_MODULES).glob("*.[ch]")))


def exported(path: str) -> str:
    """Where an export has the file of ``path``."""
    return path if path in app_paths() else f"basilisk/{path}"


def verify_all() -> dict[str, str]:
    """Reads (and so checks) every file; returns ``{path: blob hash}``.
    Also refuses entries the manifest does not list."""
    with zipfile.ZipFile(ARCHIVE) as archive:
        extra = sorted(set(archive.namelist()) - set(manifest()["files"]))
    if extra:
        raise VendoredSourceError(f"{ARCHIVE.name} holds files the manifest does not list: {extra}")
    return {path: git_blob_hash(read(path)) for path in paths()}
