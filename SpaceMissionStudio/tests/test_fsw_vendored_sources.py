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

"""The vendored Basilisk flight-software sources (SRS-F-18): Basilisk's
own bytes, from the revision the pinned wheel was built from, and enough
of them to build every exportable module."""

import re
import subprocess
import zipfile
from pathlib import Path

import pytest

from spacemissionstudio.fsw_export import catalog, cdecl, sources

_REPO = Path(__file__).resolve().parents[2]


def test_every_vendored_file_has_its_basilisk_git_blob_hash():
    """Each file's recomputed git blob hash matches the manifest, and the
    zip holds nothing the manifest does not list."""
    verified = sources.verify_all()
    assert verified == sources.manifest()["files"]
    assert sources.manifest()["basilisk_revision"] == catalog.BASILISK_REVISION
    assert sources.manifest()["basilisk_version"] == catalog.BASILISK_VERSION


def test_a_changed_file_is_refused(tmp_path, monkeypatch):
    """One changed byte in the zip and the reader refuses that file."""
    original = sources.ARCHIVE.read_bytes()
    target = "fswAlgorithms/attControl/mrpFeedback/mrpFeedback.c"
    changed = tmp_path / "changed.zip"
    with zipfile.ZipFile(sources.ARCHIVE) as source, zipfile.ZipFile(changed, "w") as out:
        for info in source.infolist():
            data = source.read(info)
            out.writestr(info, data.replace(b"K", b"k", 1) if info.filename == target else data)
    assert changed.read_bytes() != original
    monkeypatch.setattr(sources, "ARCHIVE", changed)
    sources.read.cache_clear()
    try:
        with pytest.raises(sources.VendoredSourceError, match=f"differs from Basilisk {catalog.BASILISK_REVISION[:9]}"):
            sources.read(target)
        assert sources.read("fswAlgorithms/attGuidance/inertial3D/inertial3D.c")  # the others still read
    finally:
        sources.read.cache_clear()


def test_the_parser_finds_every_field_of_every_struct():
    """One field per semicolon of the struct's body, comments left out, for
    each module's configuration and each payload: a declaration on two lines
    or a comment on two lines loses no field."""
    structs = [module.config_struct for module in catalog.MODULES.values()]
    structs += [Path(path).stem for path in sources.paths() if path.startswith(cdecl.PAYLOAD_HEADER_DIR)]
    for struct in structs:
        text = sources.read_text(cdecl.vendored_header(struct))
        text = re.sub(r"//.*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))
        body = re.search(r"typedef\s+struct\s*\w*\s*\{(.*?)\}\s*" + struct + r"\s*;", text, re.S).group(1)
        assert len(cdecl.vendored_struct(struct)) == body.count(";") > 0, struct


def test_every_module_and_include_is_present():
    """Every catalogued module's header and source are vendored (or the
    app's own, ``sources.APP_MODULES``), and every quoted include in the vendored C resolves inside them (or is a
    standard header, or the generated message interface)."""
    vendored = {*sources.paths(), *sources.app_paths()}
    for module in catalog.MODULES.values():
        assert {module.header, module.source} <= vendored, module.python_name
    for path in vendored:
        if not path.endswith((".c", ".h")):
            continue
        for include in re.findall(r'^\s*#\s*include\s+"([^"]+)"', sources.read_text(path), re.M):
            if include.startswith("cMsgCInterface/"):
                payload = include.split("/")[1].replace("Msg_C.h", "MsgPayload.h")
                assert f"architecture/msgPayloadDefC/{payload}" in vendored, (path, include)
            elif include not in {"math.h", "string.h", "stdio.h", "stdlib.h"}:
                local = f"{path.rsplit('/', 1)[0]}/{include}"
                assert include in vendored or local in vendored, (path, include)
    assert "LICENSE" in vendored and "ISC" in sources.read_text("LICENSE")


def test_the_manifest_matches_the_basilisk_tag_when_its_objects_are_here():
    """In a Basilisk clone that has the v2.13.0 objects, the manifest's
    hashes are the tree's own. CI's shallow checkouts do not have them;
    the hash test above still holds there."""
    try:
        listing = subprocess.run(["git", "-C", str(_REPO), "ls-tree", "-r", catalog.BASILISK_REVISION, "src"],  # noqa: S603,S607
                                 check=True, capture_output=True, text=True, timeout=600).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip(f"this checkout does not have Basilisk {catalog.BASILISK_REVISION[:9]}'s objects")
    tree = {line.split("\t")[1][len("src/"):]: line.split()[2] for line in listing.splitlines()}
    for path, blob in sources.manifest()["files"].items():
        if path != "LICENSE":
            assert tree[path] == blob, path
