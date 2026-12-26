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
"""The planetary ephemeris a run reads (``sim_settings.ephemeris``,
transparency R4-14/15, decisions EPH-1 to EPH-5). Basilisk-free.

* **DE430** (the default): JPL's ephemeris of 2013 that Basilisk loads,
  ``de430.bsp`` in Basilisk's support data (engine.kernels).
* **DE440**: JPL's ephemeris of 2020 (Park et al., AJ 161:105, 2021),
  NAIF's ``de440.bsp`` (114 MiB, 1549-12-31 to 2650-01-25). Not installed
  with the app: the user downloads it (Reference data, or
  ``spacemissionstudio ephemeris --fetch``) or imports a copy. The file is
  checked against the size and SHA-256 recorded here when it is installed,
  and the run records its hash again.

**Offline policy:** :func:`fetch` is the only network access, and only
the user starts it.
"""

from __future__ import annotations

import json
import shutil
import sys
import urllib.error
from dataclasses import asdict, dataclass
from datetime import datetime, UTC
from pathlib import Path

from ..hashing import file_sha256
from .. import network

_DAF_SPK_MAGIC = b"DAF/SPK "
_MANIFEST = "manifest.json"
_BLOCK_BYTES = 1 << 20  # [byte] read and written 1 MiB at a time

DEFAULT_DIR = Path.home() / ".cache" / "SpaceMissionStudio" / "ephemerides"
# Filled by an installer for every user of the install, if it carries one.
SYSTEM_DIR = Path(sys.prefix) / "share" / "spacemissionstudio" / "ephemerides"

#: The value of ``sim_settings.ephemeris`` that Basilisk's own support data gives.
DEFAULT = "DE430"


class EphemerisError(Exception):
    """A download, import or file check failed; carries the reason."""


@dataclass(frozen=True)
class Ephemeris:
    name: str  # the scenario's sim_settings.ephemeris value
    file_name: str
    url: str
    size_bytes: int  # [byte]
    sha256: str
    covers: str  # the kernel's span, ISO dates (NAIF's aa_summaries.txt)
    source: str


DE440 = Ephemeris(
    name="DE440",
    file_name="de440.bsp",
    url="https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440.bsp",
    size_bytes=119799808,  # [byte] NAIF's file of 2020-12-21
    sha256="a4ce9bf9b3282becc9f4b2ac3cebe03a2ae7599981aabd7265fd8482fff7c4b5",
    covers="1549-12-31/2650-01-25",
    source="JPL DE440 (Park, Folkner, Williams, Boggs, AJ 161:105, 2021) via NAIF's generic kernels",
)

#: The ephemerides a user installs; DE430 comes with Basilisk's support data.
DOWNLOADABLE: dict[str, Ephemeris] = {DE440.name: DE440}


@dataclass
class InstalledEphemeris:
    name: str
    path: str
    source: str  # URL or the imported file's original path
    size_bytes: int  # [byte]
    sha256: str
    installed_utc: str


def _check(ephemeris: Ephemeris, path: Path) -> None:
    with open(path, "rb") as handle:
        if handle.read(len(_DAF_SPK_MAGIC)) != _DAF_SPK_MAGIC:
            raise EphemerisError(f"{path.name} is not a SPICE SPK kernel (no DAF/SPK header)")
    size = path.stat().st_size
    if size != ephemeris.size_bytes:
        raise EphemerisError(f"{path.name} has {size} bytes, NAIF's {ephemeris.file_name} has "
                             f"{ephemeris.size_bytes}")
    if file_sha256(path) != ephemeris.sha256:
        raise EphemerisError(f"{path.name} is not NAIF's {ephemeris.file_name} (its SHA-256 differs)")


def _entries(directory: Path) -> list[dict]:
    try:
        entries = json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return entries if isinstance(entries, list) else []


def installed(name: str = DE440.name, directory: Path | None = None) -> InstalledEphemeris | None:
    """The installed ephemeris ``name``, if its file is still there with
    the size it was installed with. Without ``directory``: the user's
    files, else the install-wide ones."""
    directories = [Path(directory)] if directory is not None else [DEFAULT_DIR, SYSTEM_DIR]
    for folder in directories:
        for entry in _entries(folder):
            try:
                found = InstalledEphemeris(**{key: entry[key] for key in InstalledEphemeris.__dataclass_fields__})
            except (KeyError, TypeError):
                continue
            path = Path(found.path)
            if found.name == name and path.is_file() and path.stat().st_size == found.size_bytes:
                return found
    return None


def _install(ephemeris: Ephemeris, staged: Path, source: str, directory: Path) -> InstalledEphemeris:
    _check(ephemeris, staged)
    destination = directory / ephemeris.file_name
    shutil.move(str(staged), str(destination))
    found = InstalledEphemeris(ephemeris.name, str(destination), source, destination.stat().st_size,
                               file_sha256(destination), datetime.now(UTC).replace(microsecond=0).isoformat())
    entries = [entry for entry in _entries(directory) if entry.get("name") != ephemeris.name]
    (directory / _MANIFEST).write_text(json.dumps(entries + [asdict(found)], indent=2), encoding="utf-8")
    return found


def fetch(name: str = DE440.name, directory: Path | None = None, timeout_s: float = 600.0) -> InstalledEphemeris:
    """Download the ephemeris ``name`` from NAIF, check it and install it.
    **Network access: only call after the user agreed.** Written 1 MiB at
    a time to a ``.part`` file, never more bytes than the file has."""
    ephemeris = DOWNLOADABLE[name]
    directory = Path(directory) if directory else DEFAULT_DIR
    directory.mkdir(parents=True, exist_ok=True)
    part = directory / (ephemeris.file_name + ".part")
    try:
        written = 0
        try:
            with network.open_url(ephemeris.url, "planetary_ephemeris", timeout_s=timeout_s,
                                  headers={"User-Agent": "SpaceMissionStudio"}) as response, part.open("wb") as out:
                while block := response.read(_BLOCK_BYTES):
                    written += len(block)
                    if written > ephemeris.size_bytes:
                        raise EphemerisError(f"{ephemeris.url} is larger than {ephemeris.size_bytes} bytes")
                    out.write(block)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise EphemerisError(f"could not fetch {ephemeris.url}: {exc}") from exc
        return _install(ephemeris, part, ephemeris.url, directory)
    finally:
        if part.exists():
            part.unlink()


def import_file(path, name: str = DE440.name, directory: Path | None = None) -> InstalledEphemeris:
    """Install the ephemeris ``name`` from a copy on disk (e.g. removable media)."""
    ephemeris = DOWNLOADABLE[name]
    source = Path(path)
    directory = Path(directory) if directory else DEFAULT_DIR
    part = directory / (ephemeris.file_name + ".part")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, part)
        return _install(ephemeris, part, str(source), directory)
    except OSError as exc:
        raise EphemerisError(f"could not import {source.name}: {exc}") from exc
    finally:
        if part.exists():
            part.unlink()
