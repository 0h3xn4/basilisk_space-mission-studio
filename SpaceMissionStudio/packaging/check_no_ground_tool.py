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
"""Check that a package has no code of a ground tool or of NASA cFS.

The app writes files for ground tools such as Yamcs and AIT-Core and
exchanges packets with them. They stay separate programs with their own
licences, so nothing of them may be in a package of the app
(docs/ground-link/GROUND_LINK_PLAN.md, section 10.4). The tools that only
build the ground link, bsk-sdk and SWIG, may not be in one either (GL-12).
Nor may NASA cFS: the user gets it from NASA (CFS-69).

Usage: ``python check_no_ground_tool.py PATH...``, where a PATH is a
folder or a wheel. The check looks for

- a Java archive or class file, by its name and by its content;
- a package, a module or an installed distribution with the name of a
  ground tool or a build tool;
- a Python import of one;
- a text with the notice of the GNU Affero General Public License;
- a class name of Yamcs;
- a program or a source file of cFS, by its name or by the notice at its start.

``ALLOWED`` lists each file of the app that may have one of these, with
the reason. Exit status 0 when nothing is found, else 1.
"""

import fnmatch
import io
import re
import sys
import zipfile
from pathlib import Path

#: The names under which the tools install themselves, in lower case, with "_" for "-" and ".".
GROUND_TOOLS = ("yamcs", "yamcs_client", "yamcs_cli", "yamcs_core", "ait", "ait_core", "ait_gui", "ait_dsn", "openc3",
                "openc3_cosmos", "cosmos", "openmct", "space_packet_parser")
BUILD_TOOLS = ("bsk_sdk", "swig", "libclang")
NAMES = frozenset(GROUND_TOOLS + BUILD_TOOLS)

#: The files that may have a finding: (finding, pattern of the path, reason).
ALLOWED = (
    ("name", "*/spacemissionstudio/ground_link/writers/yamcs.py", "the app's own writer of files for Yamcs"),
    ("name", "*/spacemissionstudio/ground_link/writers/ait.py", "the app's own writer of files for AIT-Core"),
    ("class", "*/spacemissionstudio/ground_link/writers/yamcs.py", "Yamcs reads its class names in its configuration"),
    ("class", "*/spacemissionstudio/help/docs/user-manual/ground-link.md", "the address of a file that the user downloads"),
)

_JAVA = (".jar", ".war", ".ear", ".jmod", ".class")
_LARGEST_TEXT = 4_000_000  # [byte]
_IMPORT = re.compile(rb"^[ \t]*(?:from|import)[ \t]+(?:" + b"|".join(sorted(
    (name.encode() for name in NAMES), key=len, reverse=True)) + rb")(?=[ \t.,\r\n])", re.MULTILINE)
#: Its text, a file's notice or a licence field. The GPL 3 and the EUPL also name this licence: that is no notice.
_AGPL = re.compile(rb"GNU\s+AFFERO\s+GENERAL\s+PUBLIC\s+LICENSE\s+Version\s+3|terms\s+of\s+the\s+GNU\s+Affero\s+General"
                   rb"|Licen[sc]e(?:-Identifier|-Expression)?:\s*\"?(?:GNU\s+)?A(?:GPL|ffero)", re.IGNORECASE)
_CLASS = re.compile(rb"\borg[./]yamcs\b")
#: The program, the headers of its core and of its operating system layer, and the first line of each of its files.
_CFS_FILE = re.compile(r"(?:^|/)(?:core-cpu\d+(?:\.exe)?|(?:cfe|osapi|cfe_\w+|osapi-[\w-]+)\.[ch])$", re.IGNORECASE)
_CFS_NOTICE = re.compile(rb"NASA\s+Docket\s+No\.\s+GSC-")


def _named(path: str) -> bool:
    """Whether a folder, a module or a distribution of ``path`` has the name of a tool."""
    for part in path.split("/"):
        stem = re.sub(r"(-\d[^/]*)?\.(dist-info|egg-info|data)$", "", part)
        stem = re.sub(r"(\.[\w-]+)?\.(py|pyc|pyi|so|pyd|dll|exe)$", "", stem)
        if re.sub(r"[-.]", "_", stem).lower() in NAMES:
            return True
    return False


def _java(path: str, content: bytes) -> bool:
    if path.lower().endswith(_JAVA) or content[:4] == b"\xca\xfe\xba\xbe":
        return True
    if content[:4] != b"PK\x03\x04":
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            return "META-INF/MANIFEST.MF" in archive.namelist()
    except zipfile.BadZipFile:
        return False


def _files(root: Path):
    """(path with "/", content) of each file. The content of a large file is only its start: it is not a text."""
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if path.is_file() and not path.is_symlink():
                with path.open("rb") as stream:
                    head = stream.read(4)
                    large = head != b"PK\x03\x04" and path.stat().st_size > _LARGEST_TEXT
                    yield path.relative_to(root).as_posix(), head if large else head + stream.read()
        return
    with zipfile.ZipFile(root) as archive:
        for name in archive.namelist():
            if not name.endswith("/"):
                yield name, archive.read(name)


def findings(root: Path) -> list[str]:
    """What of a ground tool, a build tool or cFS is in ``root``, a folder or a wheel."""
    found = []
    for path, content in _files(root):
        source = re.sub(r"__pycache__/([^/.]+)\.[^/]*\.pyc$", r"\1.py", path)  # allowed as its source file is
        seen = [("java", "a Java file", _java(path, content)), ("name", "the name of a tool", _named(path)),
                ("import", "imports a tool", path.endswith(".py") and _IMPORT.search(content) is not None),
                ("agpl", "a notice of the AGPL", _AGPL.search(content) is not None),
                ("class", "a class name of Yamcs", _CLASS.search(content) is not None),
                ("cfs", "code of NASA cFS", _CFS_FILE.search(path) or _CFS_NOTICE.search(content))]
        for kind, text, there in seen:
            if there and not any(kind == allowed and fnmatch.fnmatchcase("/" + source, pattern)
                                 for allowed, pattern, _reason in ALLOWED):
                found.append(f"{path}: {text}")
    return found


def main(argv: list[str]) -> int:
    if not argv:
        print("name a folder or a wheel", file=sys.stderr)
        return 2
    found = [f"{root}: {line}" for root in argv for line in findings(Path(root))]
    for line in found:
        print(f"GROUND TOOL CHECK: {line}", file=sys.stderr)
    if not found:
        print("No code of a ground tool or of NASA cFS in " + ", ".join(argv))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
