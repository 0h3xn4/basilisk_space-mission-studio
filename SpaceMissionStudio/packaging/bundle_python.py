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
"""Build the private Python that the .deb and the Windows setup program ship.

Unpacks a pinned, relocatable CPython into ``--dest`` (Linux:
python-build-standalone; Windows: the project's own stack, built with GCC
so that nothing of Microsoft's runtime is in it, ``windows_stack.py``),
installs Basilisk and SpaceMissionStudio into it at the tested versions,
hash-checked (``constraints-hashes.txt``), and adds the reference data
runs read:

* Basilisk's support data (SPICE kernels, gravity fields, the magnetic
  field model, albedo maps, the tabular atmosphere profiles:
  ``kernels.ALL_SUPPORT_DATA_FILES``), fetched
  with Basilisk's own checked fetch into ``site-packages/supportData``,
  the folder Basilisk's ``dataFetcher`` reads before its download cache;
* the IERS-based Earth orientation files (NAIF ITRF93 PCKs) in
  ``earth_orientation.SYSTEM_DIR``, which every user of the install reads.

ITU-R P.676-13's data file is not bundled: ITU allows its reproduction only
with written permission, and the owner decided not to ask
(docs/legal/DATA_TERMS.md, D1). Nor is any data set whose redistribution
right is still open (owner decision Q-02, audit 2026-12): Basilisk's
gravity fields, albedo maps and atmosphere tables are fetched, then removed
again (:func:`leave_out_unclear_data`), and the wheel carries no
space-weather file. The licence gate fails if one is left.

The installers then copy that folder as it is: installing needs no Python
on the machine and no internet. Those left-out files are fetched once, on
the user's request, on the first start.

Every package is installed with ``pip install --require-hashes
--only-binary=:all:``: each file must have the SHA-256 recorded in
``constraints-hashes.txt`` (from ``hash_constraints.py``), every package
must be pinned there, and nothing is built from source. The build then
checks that each package installed is one of the pins, at its version,
and writes a software bill of materials (CycloneDX 1.6 JSON,
``SPACEMISSIONSTUDIO_SBOM.cdx.json``) next to the manifest: the CPython
build, every package with the file installed and its SHA-256 (pip's
installation report), and every data file with its SHA-256. The release
attaches it.

Run it on the platform the installer is for, since pip installs that
platform's binary wheels::

    python packaging/bundle_python.py --platform linux --dest build/python \
        --wheel dist/spacemissionstudio-<version>-py3-none-any.whl

The archive is downloaded once into ``--cache`` and always checked against
its pinned SHA-256; ``--archive`` uses a file already on disk instead.

Two environment variables give files already on disk to the download
steps (decision CI-10; the release and installer workflows set them from
the Actions cache of ``.github/actions/sms-reference-data``):

* ``SMS_SUPPORT_DATA_SEED``: a Basilisk support-data cache. Each file in
  it that matches its checksum (Basilisk's registry, else
  ``kernels.KNOWN_SHA256``) is used; the rest is downloaded.
* ``SMS_EARTH_ORIENTATION_SEED``: a folder the Earth orientation command
  installed into. Its files are used, after a check against the SHA-256
  of its manifest, only when NAIF does not answer.

The bundled files are the same either way: the support data have fixed
checksums, and the Earth orientation files are NAIF's, downloaded this
week or, in an outage, before.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

# The sibling module, however this script is started (python -I leaves its
# folder off sys.path).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from hash_constraints import normalise, read_pins  # noqa: E402
from windows_stack import NOT_PINNED, STACK_FILE, microsoft_files  # noqa: E402

#: Linux: python-build-standalone release 20261013, CPython 3.14.8, the
#: "install_only_stripped" build (relocatable, debug symbols removed). The
#: digest is the one the project publishes in the release's SHA256SUMS.
#: Windows: this project's own archive, built with GCC (windows/gcc/README.md);
#: the digest is in the log of the workflow run that published it.
PYTHON_BUILDS = {
    "linux": (
        "https://github.com/astral-sh/python-build-standalone/releases/download/20261013/"
        "cpython-3.14.8%2B20261013-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz",
        "d8faa1b588506b9e3e5a3f57807bb056d534a1641a6b10d15b6ea3f0b413b960",
    ),
    "windows": (
        "https://github.com/0h3xn4/basilisk_space-mission-studio/releases/download/windows-stack-2/"
        "sms-windows-stack-2.tar.gz",
        "6380aa0470d5f21bc4a792c339f666bd2b0cf434d0a80a08f821900438b56b7f",
    ),
}

#: The Basilisk the installers ship: the qualified version
#: (spacemissionstudio.dependencies.QUALIFIED_BASILISK_VERSION).
BASILISK_REQUIREMENT = "bsk[all]==2.13.0"

#: Written into the bundled Python: what it is and what was installed.
MANIFEST_NAME = "SPACEMISSIONSTUDIO_RUNTIME.json"
#: Written next to it: the software bill of materials (CycloneDX JSON).
SBOM_NAME = "SPACEMISSIONSTUDIO_SBOM.cdx.json"
#: The licence audit: every file of the bundle owned by a component with a
#: known licence (packaging/legal/licences.py), and the notices made from it.
LICENCE_SBOM_NAME = "SPACEMISSIONSTUDIO_LICENCES.cdx.json"
NOTICES_NAME = "THIRD_PARTY_NOTICES.txt"

_PACKAGING = Path(__file__).resolve().parent
_LEGAL = _PACKAGING / "legal"
#: Licence texts of the libraries python-build-standalone links into CPython; its
#: install_only archives carry none (packaging/legal/texts/.../README.md).
PBS_LICENCE_TEXTS = _LEGAL / "texts" / "python-build-standalone-20261013"
#: LGPL-3.0 and a notice for Qt (packaging/legal/texts/qt/README.md).
QT_LICENCE_TEXTS = _LEGAL / "texts" / "qt"
WINDOWS_QT_NOTICE = _LEGAL / "texts" / "msys2" / "QT_NOTICE.windows.txt"
#: The libraries inside Basilisk's wheels, which carry no text for them
#: (packaging/legal/texts/basilisk-2.13.0/README.md, decision LIC-1).
BSK_LICENCE_TEXTS = _LEGAL / "texts" / "basilisk-2.13.0"
#: Texts of what the Windows build of Basilisk does not hold: it has no Rust modules, and its
#: CFITSIO is a library of its own, with its text, in the stack (packaging/windows/gcc/README.md).
NOT_IN_WINDOWS_BSK = {"LICENSE.cfitsio.txt", "LICENSE.rust-std.txt"}


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def fetch_archive(platform: str, cache: Path, archive: Path | None = None) -> Path:
    """The platform's CPython archive, checked against its pinned SHA-256."""
    url, expected = PYTHON_BUILDS[platform]
    if archive is None:
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache / url.rsplit("/", 1)[1].replace("%2B", "+")
        if not archive.is_file() or sha256_of(archive) != expected:
            print(f"Downloading {url} ...", flush=True)
            partial = archive.with_suffix(archive.suffix + ".part")
            with urllib.request.urlopen(url, timeout=300) as response, partial.open("wb") as out:  # noqa: S310 (pinned https URL)
                shutil.copyfileobj(response, out)
            partial.replace(archive)
    actual = sha256_of(archive)
    if actual != expected:
        raise SystemExit(f"{archive}: SHA-256 {actual}, expected {expected}")
    return archive


def unpack(archive: Path, dest: Path) -> None:
    """Unpack the archive's top folder ``python/`` as ``dest``."""
    if dest.exists():
        raise SystemExit(f"{dest} exists; remove it first")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as scratch, tarfile.open(archive) as tar:
        tar.extractall(scratch, filter="data")
        shutil.move(str(Path(scratch) / "python"), str(dest))


def interpreter(dest: Path, platform: str) -> Path:
    return dest / ("bin/python.exe" if platform == "windows" else "bin/python3")


def stack_pins(constraints: Path, folder: Path) -> Path:
    """The pins for pip on the Windows stack: ``constraints`` without the packages that the stack takes from
    MSYS2 (:data:`windows_stack.NOT_PINNED`: Qt for Python, which PyPI has for Windows only as a Visual C++ build)."""
    taken = {normalise(name) for name in NOT_PINNED}
    lines = [line for line in constraints.read_text(encoding="utf-8").splitlines()
             if normalise(line.partition("==")[0].strip()) not in taken]
    target = folder / constraints.name
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def pip_install(python: Path, constraints: Path, requirements: list[str]) -> list[dict]:
    """Install into the bundled Python, hash-checked: each file must have a
    digest in ``constraints`` (``constraints-hashes.txt``) or on its own
    line, every package must be pinned, and none is built from source.
    -I keeps any user site-packages out. Returns pip's record of each
    package installed (installation report: file, SHA-256, metadata)."""
    env = dict(os.environ, PYTHONNOUSERSITE="1", PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_ROOT_USER_ACTION="ignore")
    with tempfile.TemporaryDirectory() as scratch:
        listing, report = Path(scratch) / "requirements.txt", Path(scratch) / "report.json"
        listing.write_text("\n".join(requirements) + "\n", encoding="utf-8")
        subprocess.run([str(python), "-I", "-m", "pip", "install", "--quiet", "--no-warn-script-location",  # noqa: S603
                        "--require-hashes", "--only-binary=:all:", "--report", str(report),
                        "-c", str(constraints), "-r", str(listing)], check=True, env=env)
        return json.loads(report.read_text(encoding="utf-8"))["install"]


def local_wheel(wheel: Path, extras: str = "gui") -> str:
    """A requirement line for a wheel on disk, with its own SHA-256 (in
    hash-checking mode every requirement needs one)."""
    name = wheel.name.split("-", 1)[0]
    return f"{name}[{extras}] @ {wheel.as_uri()} --hash=sha256:{sha256_of(wheel)}"


def installed(python: Path) -> list[str]:
    """``name==version`` of every package in the bundled Python."""
    return subprocess.run([str(python), "-I", "-m", "pip", "list", "--format=freeze",  # noqa: S603 -- no shell
                           "--disable-pip-version-check"], check=True, capture_output=True, text=True).stdout.split()


def not_pinned(packages: list[str], pins: dict, own: set[str]) -> list[str]:
    """The packages installed that are not one of the pins at its version;
    ``own`` names those that come with the CPython build or are ours."""
    problems = []
    for entry in packages:
        name, _, version = entry.partition("==")
        key = normalise(name)
        if key in own:
            continue
        if key not in pins:
            problems.append(f"{entry} is not pinned")
        elif pins[key][1] != version:
            problems.append(f"{entry} is pinned at {pins[key][1]}")
    return problems


def _licences(metadata: dict) -> list[dict]:
    """CycloneDX licences from core metadata: the SPDX expression when
    given, else a short licence field, else the trove classifiers."""
    if metadata.get("license_expression"):
        return [{"expression": metadata["license_expression"]}]
    text = (metadata.get("license") or "").strip()
    if text and "\n" not in text and len(text) <= 80:
        return [{"license": {"name": text}}]
    return [{"license": {"name": classifier.split(" :: ")[-1]}}
            for classifier in metadata.get("classifier", []) if classifier.startswith("License ::")]


def _timestamp() -> str:
    """UTC, from SOURCE_DATE_EPOCH when set (reproducible builds)."""
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    moment = (datetime.datetime.fromtimestamp(int(epoch), datetime.UTC) if epoch
              else datetime.datetime.now(datetime.UTC))
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def sbom(platform: str, manifest: dict, report: list[dict]) -> dict:
    """The bill of materials of the bundled Python (CycloneDX 1.6): the
    CPython build, each package pip installed with the file it came from
    and its SHA-256, and each data file with its SHA-256."""
    version = manifest["spacemissionstudio"]
    build = "python-build-standalone" if platform == "linux" else "SpaceMissionStudio's Windows stack, built with GCC"
    components = [{
        "type": "application", "bom-ref": "cpython", "name": f"CPython ({build})",
        "version": manifest["python"], "licenses": [{"expression": "Python-2.0"}],
        "hashes": [{"alg": "SHA-256", "content": manifest["python_build_sha256"]}],
        "externalReferences": [{"type": "distribution", "url": manifest["python_build"]}],
    }]
    components += [{
        "type": "library", "bom-ref": f"{package['name']}@{package['version']}", "name": package["name"],
        "version": package["version"], "description": "MSYS2 package in the Windows stack",
        "externalReferences": [{"type": "website", "url": package["url"]}],
    } for package in manifest.get("stack_packages", [])]
    reported = {normalise(entry["metadata"]["name"]) for entry in report}
    components += [{
        "type": "library", "bom-ref": f"pkg:pypi/{name}@{version_}", "name": name, "version": version_,
        "purl": f"pkg:pypi/{name}@{version_}", "description": "in the Windows stack, compiled with GCC",
    } for name, _, version_ in (entry.partition("==") for entry in manifest.get("stack_python", []))
        if normalise(name) not in reported]
    for item in sorted(report, key=lambda entry: normalise(entry["metadata"]["name"])):
        metadata, download = item["metadata"], item["download_info"]
        name = normalise(metadata["name"])
        if name == "spacemissionstudio":
            continue
        purl = f"pkg:pypi/{name}@{metadata['version']}"
        digest = download.get("archive_info", {}).get("hashes", {}).get("sha256")
        component = {"type": "library", "bom-ref": purl, "name": metadata["name"], "version": metadata["version"],
                     "purl": purl, "licenses": _licences(metadata),
                     "externalReferences": [{"type": "distribution", "url": download["url"]}]}
        if digest:
            component["hashes"] = [{"alg": "SHA-256", "content": digest}]
        if not component["licenses"]:
            del component["licenses"]
        components.append(component)
    components += [{"type": "file", "bom-ref": f"file:{entry['path']}", "name": entry["path"],
                    "hashes": [{"alg": "SHA-256", "content": entry["sha256"]}]} for entry in manifest["data_files"]]
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.6", "version": 1,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "metadata": {
            "timestamp": _timestamp(),
            "tools": {"components": [{"type": "application", "name": "packaging/bundle_python.py",
                                      "version": version}]},
            "component": {"type": "application", "bom-ref": f"pkg:pypi/spacemissionstudio@{version}",
                          "name": "spacemissionstudio", "version": version,
                          "purl": f"pkg:pypi/spacemissionstudio@{version}",
                          "description": f"SpaceMissionStudio {version}, the private Python of the {platform} installer",
                          "licenses": [{"expression": "EUPL-1.2"}]},
        },
        "components": components,
    }


class StepFailed(RuntimeError):
    """A step in the bundled Python failed; the message holds its exit status and the end of its
    error output (audit 2026-12 BLD-08: the build showed only a traceback of ``subprocess.run``)."""


def run_python(python: Path, code: str, env: dict | None = None) -> str:
    """Run ``code`` in the bundled Python, isolated from this checkout. Raises :class:`StepFailed`
    with the child's error output when it fails."""
    done = subprocess.run([str(python), "-I", "-c", code],  # noqa: S603 -- no shell
                          check=False, capture_output=True, text=True, env=dict(os.environ, **(env or {})))
    if done.returncode != 0:
        first = next((line for line in code.strip().splitlines() if line.strip()), "")
        tail = "\n".join((done.stderr or done.stdout or "(no output)").strip().splitlines()[-30:])
        raise StepFailed(f"a step in the bundled Python failed (exit status {done.returncode}; "
                         f"code starting {first!r}):\n{tail}")
    return done.stdout


#: A download step that fails runs again, as CI's scripts/retry_download.py does: four attempts in all,
#: a minute apart (two of three local .deb builds once stopped on one dropped connection, BLD-08).
DOWNLOAD_ATTEMPTS = 4
DOWNLOAD_PAUSE_S = 60.0  # [s]


def run_download(python: Path, code: str, env: dict | None = None, attempts: int = DOWNLOAD_ATTEMPTS,
                 pause_s: float = DOWNLOAD_PAUSE_S, sleep=time.sleep) -> str:
    """:func:`run_python` for a step that downloads: again after a failure, ``attempts`` times in
    all; the last failure is raised with its error output."""
    for attempt in range(1, attempts + 1):
        try:
            return run_python(python, code, env)
        except StepFailed as exc:
            if attempt == attempts:
                raise StepFailed(f"{exc}\n(all {attempts} attempts failed)") from exc
            print(f"Download step failed (attempt {attempt} of {attempts}), again in {pause_s:g} s:\n{exc}",
                  flush=True)
            sleep(pause_s)
    raise AssertionError("unreachable")


def make_readable(folder: Path) -> None:
    """World-readable files and folders: pooch writes its files 0600, and
    the .deb installs under /opt for every user."""
    for path in [folder, *folder.rglob("*")]:
        path.chmod(path.stat().st_mode | (0o555 if path.is_dir() else 0o444))


#: The environment variables that give files already on disk to the download steps (CI-10).
SUPPORT_DATA_SEED = "SMS_SUPPORT_DATA_SEED"
EARTH_ORIENTATION_SEED = "SMS_EARTH_ORIENTATION_SEED"


def warn(message: str) -> None:
    """A warning in the build log; a GitHub Actions annotation in a workflow run."""
    prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") == "true" else "warning: "
    print(prefix + message, flush=True)


def seed_support_data(python: Path, cache: Path) -> None:
    """Copy the files of ``SMS_SUPPORT_DATA_SEED`` that match their checksums
    into the empty download cache ``cache``; Basilisk's fetch then
    downloads only the others."""
    seed = os.environ.get(SUPPORT_DATA_SEED, "")
    if seed and Path(seed).is_dir():
        print(run_python(python, _SUPPORT_DATA_SEED, {"SMS_SEED_FROM": seed, "SMS_SEED_TO": str(cache)}).strip(),
              flush=True)


def add_earth_orientation(python: Path) -> Path:
    """Fetch the Earth orientation files into the bundled Python's
    ``earth_orientation.SYSTEM_DIR``. When NAIF does not answer, install
    those of ``SMS_EARTH_ORIENTATION_SEED`` instead, checked against their
    SHA-256, with a warning. Returns the folder."""
    try:
        return Path(run_download(python, _EOP_FETCH).strip())
    except StepFailed as exc:
        seed = os.environ.get(EARTH_ORIENTATION_SEED, "")
        if not (seed and Path(seed).is_dir()):
            raise
        warn(f"NAIF did not answer ({str(exc).splitlines()[0]}); the Earth orientation files come from {seed}, "
             "as NAIF published them when they were downloaded")
        return Path(run_python(python, _EOP_FROM_SEED, {"SMS_SEED_FROM": seed}).strip())


def add_support_data(python: Path, dest: Path) -> list:
    """Fetch the support data and the Earth orientation files into the
    bundled Python; return their records for the manifest."""
    with tempfile.TemporaryDirectory() as scratch:
        # Basilisk's own fetch (registry checksums) into an empty cache,
        # then moved to the folder dataFetcher.find_local_support_data()
        # finds: a "supportData" folder in a parent of the Basilisk package.
        seed_support_data(python, Path(scratch))
        site = Path(run_download(python, _SUPPORT_DATA_FETCH, {"BSK_SUPPORT_DATA_CACHE": scratch}).strip())
        target = site / "supportData"
        shutil.move(str(Path(scratch) / "supportData"), str(target))
    make_readable(target)
    eop_dir = add_earth_orientation(python)
    make_readable(eop_dir)
    return [{"path": path.relative_to(dest).as_posix(),
             "size_bytes": path.stat().st_size, "sha256": sha256_of(path)}
            for folder in (target, eop_dir) for path in sorted(folder.rglob("*")) if path.is_file()]


_SUPPORT_DATA_FETCH = """
from pathlib import Path
from Basilisk.utilities.supportDataTools import dataFetcher
from spacemissionstudio.engine import kernels
failed = [s for s in kernels.ensure_kernels() if not s.available]
if failed:
    raise SystemExit("support data not fetched: " + "; ".join(f"{s.filename}: {s.error}" for s in failed))
print(Path(dataFetcher.__file__).resolve().parents[3])
"""

#: Copies each support-data file of SMS_SEED_FROM (a Basilisk download cache) that
#: matches its checksum into SMS_SEED_TO, at the same relative path.
_SUPPORT_DATA_SEED = """
import hashlib, os, shutil
from pathlib import Path
from Basilisk.utilities.supportDataTools import dataFetcher
from spacemissionstudio.engine import kernels
seed, cache = Path(os.environ["SMS_SEED_FROM"]), Path(os.environ["SMS_SEED_TO"])
used, refused = 0, []
for data_file in kernels.ALL_SUPPORT_DATA_FILES:
    rel = dataFetcher.relpath(data_file)
    source = seed / rel
    expected = dataFetcher.POOCH.registry.get(rel) or kernels.KNOWN_SHA256.get(data_file.value)
    if not source.is_file() or not expected:
        continue
    algorithm, _, digest = expected.rpartition(":")
    found = hashlib.new(algorithm or "sha256")
    with source.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            found.update(block)
    if found.hexdigest() != digest.lower():
        refused.append(data_file.value)
        continue
    (cache / rel).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, cache / rel)
    used += 1
print(f"{used} support-data files from {seed} match their checksums and are used"
      + (f"; not used (checksum differs): {', '.join(refused)}" if refused else ""))
"""

#: Installs the Earth orientation files of SMS_SEED_FROM (a folder the Earth orientation command
#: installed into) into SYSTEM_DIR, each checked against the SHA-256 of its manifest, with its source.
_EOP_FROM_SEED = """
import hashlib, json, os, shutil
from pathlib import Path
from spacemissionstudio.engine import earth_orientation
seed = Path(os.environ["SMS_SEED_FROM"])
target = Path(os.environ.get("SMS_SEED_TO") or earth_orientation.SYSTEM_DIR)
target.mkdir(parents=True, exist_ok=True)
staged = []
try:
    for entry in json.loads((seed / "manifest.json").read_text(encoding="utf-8")):
        source = seed / Path(entry["path"]).name
        if hashlib.sha256(source.read_bytes()).hexdigest() != entry["sha256"]:
            raise SystemExit(f"{source}: its SHA-256 is not the one its manifest recorded")
        part = target / (source.name + ".part")
        shutil.copyfile(source, part)
        comment = source.with_suffix(".cmt")
        staged.append((source.name, part, comment.read_text(encoding="utf-8") if comment.exists() else "",
                       entry["source"]))
    if not staged:
        raise SystemExit(f"{seed} holds no Earth orientation files")
    earth_orientation._install(target, staged)
finally:
    for _name, part, _comment, _source in staged:
        if part.exists():
            part.unlink()
print(target)
"""

_EOP_FETCH = """
from spacemissionstudio.engine import earth_orientation
earth_orientation.fetch(earth_orientation.SYSTEM_DIR)
print(earth_orientation.SYSTEM_DIR)
"""

#: Run with an empty download cache and no network: every support-data file
#: (but those left out for their licence, SMS_LEFT_OUT) and the Earth
#: orientation files must come from the bundle.
_OFFLINE_CHECK = """
import json, os, socket
def _refuse(*args, **kwargs):
    raise OSError("network access during the bundle check")
socket.socket.connect = _refuse
socket.create_connection = _refuse
from pathlib import Path
from Basilisk.utilities.supportDataTools import dataFetcher
from spacemissionstudio.engine import earth_orientation, kernels
local = Path(dataFetcher.LOCAL_SUPPORT)
left_out = set(json.loads(os.environ.get("SMS_LEFT_OUT", "[]")))
for data_file in kernels.ALL_SUPPORT_DATA_FILES:
    if data_file.value in left_out:
        continue
    assert local in kernels.cached_path(data_file).parents, data_file
assert earth_orientation.installed(earth_orientation.SYSTEM_DIR), "no Earth orientation files"
"""


def recompile(python: Path, dest: Path, prefix: str) -> None:
    """Rewrite every module's bytecode as if compiled at ``prefix``, where
    the installer puts ``dest``: tracebacks then name the installed files,
    not this build folder. Hash-based and unchecked, so the bytecode stays
    valid whatever modification times the installer gives the files.
    PySide6's ``*.tmpl.py`` deployment templates are not Python and are left out."""
    subprocess.run([str(python), "-I", "-m", "compileall", "-q", "-f", "-j", "0", "-x", r"\.tmpl\.py$",  # noqa: S603
                    "-s", str(dest), "-p", prefix, "--invalidation-mode", "unchecked-hash", str(dest)],
                   check=True, stdout=subprocess.DEVNULL)


def relocate_earth_orientation(dest: Path, prefix: str) -> None:
    """``earth_orientation`` records each file's absolute path in its
    manifest; point them at ``prefix``, where the installer puts ``dest``.
    (The Windows setup does the same at install time, for the folder
    chosen there.)"""
    for manifest in dest.glob("share/spacemissionstudio/earth_orientation/manifest.json"):
        folder = manifest.parent.relative_to(dest).as_posix()
        entries = json.loads(manifest.read_text(encoding="utf-8"))
        for entry in entries:
            entry["path"] = f"{prefix.rstrip('/')}/{folder}/{Path(entry['path']).name}"
        manifest.write_text(json.dumps(entries, indent=2), encoding="utf-8")


#: Modules the app does not use, removed from the bundle (owner's decision D9,
#: docs/legal/OBLIGATIONS.md): fewer licences to carry, a smaller installer.
#: Qt: the modules Qt 6.11 offers only under the GPL v3 (https://doc.qt.io/qt-6.11/licensing.html,
#: read 2026-11-10: Canvas Painter, CoAP, Graphs, GRPC, HTTP Server, Lottie Animation, MQTT, Network
#: Authorization, Qml Compiler, Quick 3D and Quick 3D Physics, Quick Timeline, Virtual Keyboard, Wayland
#: Compositor) and the plugins that load them. CPython: Tcl/Tk (tkinter, IDLE, turtle) and _dbm (Berkeley DB).
#: Matched case-insensitively against each path relative to the bundle.
PRUNE_QT = re.compile(
    r"site-packages/PySide6/.*(canvaspainter|coap|qtgraphs|qt6graphs|graphswidgets|grpc|httpserver|lottie|mqtt"
    r"|networkauth|qmlcompiler|quick3d|quicktimeline|qtquick/timeline|virtualkeyboard|waylandcompositor"
    r"|waylandeglcompositorhwintegration|qtwayland/compositor|wayland-graphics-integration-server"
    r"|assetimporters/|plugins/qmllint/)", re.IGNORECASE)
PRUNE_PYTHON = re.compile(
    r"^lib/python3\.\d+/((tkinter|idlelib|turtledemo)(/|$)|turtle\.py)"
    r"|^lib/python3\.\d+/lib-dynload/(_tkinter|_dbm)"
    r"|^lib/(tcl\d|tk\d|itcl\d|thread\d|libtcl\d|libtk\d)|^bin/idle", re.IGNORECASE)

#: Files the app never reads, removed for size (audit 2026-12 BLD-12): Qt's translations (the app loads no
#: QTranslator; Qt WebEngine's own locales in ``qtwebengine_locales/`` stay), Basilisk's static libraries
#: (only a C++ build links them), and bokeh with tornado, its web server: Basilisk requires bokeh only for
#: ``utilities/MonteCarlo/AnalysisBaseClass``, which the app does not import
#: (tests/test_bundle_build.py checks that no module of the app imports them). Also the Windows launchers
#: inside pip (``distlib/*.exe``) and the commands pip makes from them (``bin/*.exe``): Microsoft's compiler
#: linked parts of its runtime library into them (decisions WIN-2 and WIN-3), and the app starts none.
PRUNE_SIZE = re.compile(
    r"site-packages/PySide6/(Qt/)?translations/[^/]+\.qm$"
    r"|site-packages/Basilisk/.*\.a$"
    r"|site-packages/(bokeh|tornado)/"
    r"|^lib/python3\.\d+/site-packages/pip/_vendor/distlib/[^/]+\.exe$"
    r"|^bin/(?!python\.exe$|pythonw\.exe$|QtWebEngineProcess\.exe$)[^/]+\.exe$", re.IGNORECASE)

#: The texts of the libraries that :data:`PRUNE_PYTHON` removes with ``_tkinter`` and
#: ``_dbm`` (Tcl/Tk, Tix, the X11 client libraries, Berkeley DB): not copied into the bundle.
PRUNED_LIBRARY_TEXTS = {"LICENSE.bdb.txt", "LICENSE.libX11.txt", "LICENSE.libXau.txt", "LICENSE.libxcb.txt",
                        "LICENSE.tcl.txt", "LICENSE.tix.txt"}


def prune_unused(dest: Path) -> list[str]:
    """Delete the files of :data:`PRUNE_QT`, :data:`PRUNE_PYTHON` and :data:`PRUNE_SIZE` under ``dest``;
    return their relative paths. Their ``RECORD`` entries stay, as after a manual deletion; the licence
    gate only looks at files that exist."""
    removed = []
    for path in sorted(dest.rglob("*"), reverse=True):  # files before the folders that hold them
        relative = path.relative_to(dest).as_posix()
        if not (PRUNE_QT.search(relative) or PRUNE_PYTHON.search(relative) or PRUNE_SIZE.search(relative)):
            continue
        if path.is_dir() and not path.is_symlink():
            if not any(path.iterdir()):
                path.rmdir()
            continue
        path.unlink()
        removed.append(relative)
    return removed


def link_duplicate_libraries(dest: Path) -> list[str]:
    """Linux only: replace each byte-identical copy of a shared library in the same folder with a
    symbolic link to the copy with the longest name (``libavcodec.so`` and ``libavcodec.so.61`` ->
    ``libavcodec.so.61.19.101``). A wheel cannot hold links, so PySide6's carries three copies of each
    FFmpeg library (audit 2026-12 BLD-12). Returns the relative paths that became links."""
    groups: dict[tuple, list[Path]] = {}
    for path in dest.rglob("*.so*"):
        if path.is_file() and not path.is_symlink() and re.search(r"\.so(\.\d+)*$", path.name):
            groups.setdefault((path.parent, path.stat().st_size), []).append(path)
    linked = []
    for paths in groups.values():
        by_digest: dict[str, list[Path]] = {}
        for path in paths if len(paths) > 1 else []:
            by_digest.setdefault(sha256_of(path), []).append(path)
        for same in by_digest.values():
            if len(same) < 2:
                continue
            keep = max(same, key=lambda p: (len(p.name), p.name))
            for copy in same:
                if copy != keep:
                    copy.unlink()
                    copy.symlink_to(keep.name)
                    linked.append(copy.relative_to(dest).as_posix())
    return sorted(linked)


def _tool(path: Path):
    """The script ``path`` of this checkout as a module."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("smstudio_" + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _licences_tool():
    """``packaging/legal/licences.py``, loaded from this checkout."""
    return _tool(_LEGAL / "licences.py")


def ground_tool_gate(dest: Path) -> None:
    """Stops the build when the bundle has code of a ground tool or of cFS (``check_no_ground_tool.py``)."""
    found = _tool(_PACKAGING / "check_no_ground_tool.py").findings(dest)
    if found:
        raise SystemExit("code of a ground tool, a build tool or NASA cFS in the bundle: " + "; ".join(found[:40]))


#: The C++ libraries of the app (build_core.sh), and the check that the bundled Python can use each of them.
NATIVE_LIBRARIES = ("sms_core", "sms_pages", "sms_plots", "sms_style", "sms_view3d")
_NATIVE_CHECK = """
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from spacemissionstudio import native
from spacemissionstudio.gui import native_pages, native_plots, native_view3d
from spacemissionstudio.gui.theme import native_style
found = {"sms_core": native.core, "sms_pages": native_pages.library, "sms_plots": native_plots.library,
         "sms_style": native_style.library, "sms_view3d": native_view3d.library}
missing = sorted(name for name, library in found.items() if library() is None)
if missing:
    raise SystemExit("C++ libraries that the bundled app cannot use: " + ", ".join(missing))
"""
#: The same for the ground link's extension of Basilisk, a folder of its own (decision GL-28).
_EXTENSION_CHECK = """
from spacemissionstudio.ground_link.extension import extension
if extension() is None:
    raise SystemExit("the bundled app cannot use the ground link's extension of Basilisk")
"""
#: And for the modules of each step (decision STEP-1): without them the app would only be slower.
_STEP_CHECK = """
from spacemissionstudio.engine.step_modules import extension
if extension() is None:
    raise SystemExit("the bundled app cannot use its C++ modules of a run's steps")
"""


#: And for the user's own controller (decision CTL-7): extension() raises where it cannot be used. Without the
#: module of the torque rods (ROD-2) the app would run the one in Python and be slower.
_CONTROLLER_CHECK = """
from spacemissionstudio.engine.controller_extension import extension, rod_momentum
extension()
if rod_momentum() is None:
    raise SystemExit("the bundled app cannot use its C module of the torque rods")
"""


def add_native_libraries(python: Path, dest: Path, folder: Path) -> list[str]:
    """Copy the app's C++ libraries for Windows from ``folder`` into the bundled app, and load each one
    there (decision WIN-9): the app would only log one that does not fit, and be slow. Returns their paths."""
    package = next(dest.glob("lib/python3.*/site-packages/spacemissionstudio"))
    added = []
    for name in NATIVE_LIBRARIES:
        target = package / "_native" / f"lib{name}.dll"
        target.parent.mkdir(exist_ok=True)
        shutil.copy2(folder / target.name, target)
        added.append(target.relative_to(dest).as_posix())
    run_python(python, _NATIVE_CHECK)
    if (folder / "ground_link").is_dir():  # a release before 2.37.0 has none
        target = package / "_native" / "ground_link"
        shutil.copytree(folder / "ground_link", target, dirs_exist_ok=True)
        added.append(target.relative_to(dest).as_posix())
        run_python(python, _EXTENSION_CHECK)
    if (folder / "step_modules").is_dir():
        target = package / "_native" / "step_modules"
        shutil.copytree(folder / "step_modules", target, dirs_exist_ok=True)
        added.append(target.relative_to(dest).as_posix())
        run_python(python, _STEP_CHECK)
    if (folder / "controller").is_dir():
        target = package / "_native" / "controller"
        shutil.copytree(folder / "controller", target, dirs_exist_ok=True)
        added.append(target.relative_to(dest).as_posix())
        run_python(python, _CONTROLLER_CHECK)
    return added


def leave_out_unclear_data(dest: Path) -> list[str]:
    """Delete the files of every data set whose redistribution right is open or restricted
    (``components.json``, no ``waived_by``) from the bundle; return their relative paths.

    Owner decision Q-02 (audit 2026-12): a package carries a data file only where its licence allows
    redistribution; anything unclear is left out. Today: Basilisk's gravity fields, albedo maps and
    atmosphere tables (docs/legal/DATA_TERMS.md D4). The user fetches them once on the first start
    (Home › Fetch or update reference data, or ``spacemissionstudio kernels-status``)."""
    unclear = _licences_tool().unclear_data_files(dest)
    for relative in unclear:
        (dest / relative).unlink()
    return unclear


def basilisk_texts(platform: str) -> list[Path]:
    """The licence texts of the libraries inside Basilisk on ``platform``."""
    return [text for text in sorted(BSK_LICENCE_TEXTS.glob("*.txt"))
            if platform != "windows" or text.name not in NOT_IN_WINDOWS_BSK]


def licence_gate(platform: str, dest: Path, mode: str) -> None:
    """Write the licence texts, the licence SBOM and THIRD_PARTY_NOTICES into the bundle, and run
    the gate (packaging/legal/licences.py check). ``mode`` is ``fail`` (a problem stops the build),
    ``warn`` (a problem is printed) or ``off``. Both platforms default to ``fail``. Data whose redistribution right is open fails
    too (Q-02); :func:`leave_out_unclear_data` has removed those files before (docs/legal/OBLIGATIONS.md)."""
    if mode == "off":
        return
    licences = _licences_tool()
    target = dest / "licenses"
    target.mkdir(exist_ok=True)
    for text in sorted(QT_LICENCE_TEXTS.glob("*.txt")):  # PySide6's wheels carry no licence text
        shutil.copy2(text, target / text.name)
    if platform == "windows":  # other versions of Qt and PySide6, and other source archives
        shutil.copy2(WINDOWS_QT_NOTICE, target / "QT_NOTICE.txt")
    for text in basilisk_texts(platform):
        shutil.copy2(text, target / text.name)
    if platform == "linux":  # the Windows stack brings the texts of its libraries (licenses/msys2)
        for text in sorted(PBS_LICENCE_TEXTS.glob("LICENSE.*.txt")):
            if text.name not in PRUNED_LIBRARY_TEXTS:
                shutil.copy2(text, target / text.name)
    sbom_data = licences.build_sbom(dest, f"spacemissionstudio-{platform}")
    (dest / LICENCE_SBOM_NAME).write_text(json.dumps(sbom_data, indent=2) + "\n", encoding="utf-8")
    licences.write_notices(sbom_data, dest, dest / NOTICES_NAME)
    lines = licences.check(sbom_data, dest, dest / NOTICES_NAME)
    failures = [line for line in lines if not line.startswith("WARN")]
    shown = lines if len(lines) <= 400 else lines[:400]  # a first Windows run lists thousands of files
    for line in shown:
        print(line if line.startswith("WARN") else "LICENCE GATE: " + line, flush=True)
    if len(lines) > len(shown):
        print(f"LICENCE GATE: ... and {len(lines) - len(shown)} more lines", flush=True)
    report = os.environ.get("SMS_LICENCE_REPORT")
    if report:
        Path(report).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if failures and mode == "fail":
        raise SystemExit(f"licence gate: {len(failures)} problems (see above; docs/legal/OBLIGATIONS.md)")


def bundle(platform: str, dest: Path, wheel: Path, constraints: Path, cache: Path,
           archive: Path | None = None, prefix: str | None = None, licence_mode: str | None = None,
           native: Path | None = None) -> dict:
    """Unpack the pinned CPython into ``dest``, install Basilisk and the
    wheel and add the reference data."""
    url, expected = PYTHON_BUILDS[platform]
    unpack(fetch_archive(platform, cache, archive), dest)
    python = interpreter(dest, platform)
    if platform == "windows":  # the stack's own packages must be the pinned versions too
        own = {normalise(name) for name in NOT_PINNED} | {"pip", "spacemissionstudio"}
    else:
        own = {normalise(entry.partition("==")[0]) for entry in installed(python)} | {"spacemissionstudio"}
    with tempfile.TemporaryDirectory() as scratch:
        pins = stack_pins(constraints, Path(scratch)) if platform == "windows" else constraints
        print(f"Installing {BASILISK_REQUIREMENT} (hash-checked) ...", flush=True)
        report = pip_install(python, pins, [BASILISK_REQUIREMENT])
        print(f"Installing {wheel.name}[gui] (hash-checked) ...", flush=True)
        report += pip_install(python, pins, [local_wheel(wheel)])
    problems = not_pinned(installed(python), read_pins(constraints), own)
    if problems:
        raise SystemExit("installed but not pinned in " + constraints.name + ": " + "; ".join(problems))
    print("Fetching the support data and the Earth orientation files ...", flush=True)
    data = add_support_data(python, dest)
    left_out = leave_out_unclear_data(dest)
    data = [entry for entry in data if entry["path"] not in left_out]
    print(f"Left out {len(left_out)} data files whose redistribution right is not clear (Q-02): "
          + ", ".join(sorted({Path(path).name for path in left_out})), flush=True)
    removed = prune_unused(dest)
    print(f"Removed {len(removed)} files the app does not use (GPL-only Qt modules, Tcl/Tk, dbm, Qt translations, "
          "Basilisk's static libraries, bokeh and tornado)", flush=True)
    if native is not None:
        print("Added the C++ libraries: " + ", ".join(add_native_libraries(python, dest, native)), flush=True)
    if platform == "windows":
        microsoft = microsoft_files(dest)
        if microsoft:
            raise SystemExit("Microsoft's runtime files in the bundle (decision WIN-3): " + "; ".join(microsoft[:40]))
    if platform == "linux":
        linked = link_duplicate_libraries(dest)
        print(f"Replaced {len(linked)} duplicate shared libraries with links", flush=True)
    with tempfile.TemporaryDirectory() as empty_cache:
        run_python(python, _OFFLINE_CHECK, {"BSK_SUPPORT_DATA_CACHE": empty_cache,
                                            "SMS_LEFT_OUT": json.dumps(sorted({Path(p).name for p in left_out}))})
    check = json.loads(run_python(
        python, "import json, sys, Basilisk, PySide6, spacemissionstudio; "
        "print(json.dumps({'python': sys.version.split()[0], "
        "'spacemissionstudio': spacemissionstudio.__version__, 'PySide6': PySide6.__version__}))"))
    stack = {}
    if platform == "windows":
        record = json.loads((dest / STACK_FILE).read_text(encoding="utf-8"))
        stack = {"stack_python": record["python"], "stack_packages": [
            {key: package[key] for key in ("name", "version", "url")} for package in record["packages"]]}
    manifest = {"python_build": url, "python_build_sha256": expected, **check,
                "packages": sorted(installed(python), key=str.lower), "data_files": data,
                "data_files_left_out": left_out, "sbom": SBOM_NAME, **stack}
    if prefix:
        print(f"Compiling the bytecode for {prefix} ...", flush=True)
        recompile(python, dest, prefix)
        relocate_earth_orientation(dest, prefix)
    (dest / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (dest / SBOM_NAME).write_text(json.dumps(sbom(platform, manifest, report), indent=2) + "\n", encoding="utf-8")
    licence_gate(platform, dest, licence_mode or "fail")
    ground_tool_gate(dest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n", 1)[0])
    parser.add_argument("--platform", choices=sorted(PYTHON_BUILDS),
                        default="windows" if sys.platform == "win32" else "linux")
    parser.add_argument("--dest", type=Path, help="folder to create (must not exist)")
    parser.add_argument("--wheel", type=Path, help="the SpaceMissionStudio wheel to install")
    parser.add_argument("--unpack-only", action="store_true", help="only fetch, check and unpack the Python "
                        "(CI tests the app on the one the Windows setup program ships)")
    parser.add_argument("--print-archive", action="store_true", help="only print the archive's url= and sha256=")
    parser.add_argument("--constraints", type=Path, default=_PACKAGING / "constraints-hashes.txt",
                        help="the pins with their SHA-256 (hash_constraints.py writes it)")
    parser.add_argument("--cache", type=Path, default=_PACKAGING / ".python-build-cache",
                        help="where the CPython archive is downloaded")
    parser.add_argument("--archive", type=Path, help="a CPython archive already on disk (still checked)")
    parser.add_argument("--sha256", help="with --archive: its SHA-256 in place of the pinned one, to try a new Windows "
                        "stack before it is pinned; never for a release")
    parser.add_argument("--prefix", help="the folder the installer puts DEST in, when fixed (the .deb: "
                        "/opt/spacemissionstudio/python); the bytecode then names it")
    parser.add_argument("--licence-gate", choices=("fail", "warn", "off"),
                        help="what a licence problem does (legal/licences.py): default fail")
    parser.add_argument("--native", type=Path, help="Windows: the folder with the app's C++ libraries, which "
                        "build_core.sh built (the .deb gets its own from build_deb.sh)")
    args = parser.parse_args(argv)
    if args.sha256:
        if args.archive is None:
            parser.error("--sha256 needs --archive")
        PYTHON_BUILDS[args.platform] = (args.archive.resolve().as_uri(), args.sha256.lower())
    if args.print_archive:
        print("url={}\nsha256={}".format(*PYTHON_BUILDS[args.platform]))
        return 0
    if args.dest is None or (args.wheel is None and not args.unpack_only):
        parser.error("--dest and --wheel are needed")
    if args.unpack_only:
        unpack(fetch_archive(args.platform, args.cache, args.archive), args.dest.resolve())
        return 0
    manifest = bundle(args.platform, args.dest.resolve(), args.wheel.resolve(), args.constraints.resolve(),
                      args.cache, args.archive, args.prefix, args.licence_gate, args.native)
    print(f"Bundled Python {manifest['python']} with SpaceMissionStudio {manifest['spacemissionstudio']} "
          f"and {len(manifest['packages'])} packages in {args.dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
