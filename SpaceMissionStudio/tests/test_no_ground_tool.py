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
"""The check that a package has no code of a ground tool
or of NASA cFS (packaging/check_no_ground_tool.py, decisions GL-63 and CFS-69): it finds each kind of
planted file, and lets the app's own writers and texts pass."""

import importlib.util
import zipfile
from pathlib import Path

import pytest

_TOOL = Path(__file__).resolve().parents[1]
_SITE = "lib/python3.14/site-packages"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("check_no_ground_tool", _TOOL / "packaging" / "check_no_ground_tool.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _archive(path: Path, member: str) -> bytes:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr(member, "x")
    return path.read_bytes()


@pytest.mark.parametrize("path, content, finding", [
    ("share/yamcs-core-5.14.3.jar", b"PK", "a Java file"),
    ("share/Server.class", b"\xca\xfe\xba\xbe\x00", "a Java file"),
    (f"{_SITE}/ait/core/tlm.py", b"import os\n", "the name of a tool"),
    (f"{_SITE}/yamcs/client/__init__.py", b"", "the name of a tool"),
    (f"{_SITE}/ait_core-3.1.2.dist-info/METADATA", b"Name: x\n", "the name of a tool"),
    (f"{_SITE}/bsk_sdk/__init__.py", b"", "the name of a tool"),
    (f"{_SITE}/spacemissionstudio/ground_link/session.py", b"def f():\n    from yamcs.client import YamcsClient\n", "imports a tool"),
    (f"{_SITE}/spacemissionstudio/new.py", b"import ait\n", "imports a tool"),
    (f"{_SITE}/other/mdb.xml", b"<!-- under the terms of the GNU Affero General Public License -->", "a notice of the AGPL"),
    (f"{_SITE}/other-1.0.dist-info/METADATA", b"Name: other\nLicense-Expression: AGPL-3.0-only\n", "a notice of the AGPL"),
    (f"{_SITE}/spacemissionstudio/config.yaml", b"class: org.yamcs.tctm.TcpTmDataLink\n", "a class name of Yamcs"),
    ("share/cfs/core-cpu1", b"\x7fELF", "code of NASA cFS"),
    (f"{_SITE}/spacemissionstudio/cfs/cfe_sb.h", b"", "code of NASA cFS"),
    (f"{_SITE}/spacemissionstudio/cfs/table.c", b"/***\n * NASA Docket No. GSC-19,200-1, and identified as \"cFS Draco\"\n",
     "code of NASA cFS"),
])
def test_a_planted_file_is_found(check, tmp_path, path, content, finding):
    """Each kind of file fails the check, with its path and what was found."""
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_bytes(content)
    assert f"{path}: {finding}" in check.findings(tmp_path)
    assert check.main([str(tmp_path)]) == 1


def test_a_java_archive_with_another_name_is_found(check, tmp_path):
    """The content decides, too; a package of data in the same format is no Java archive."""
    (tmp_path / "server.bin").write_bytes(_archive(tmp_path / "a.zip", "META-INF/MANIFEST.MF"))
    (tmp_path / "a.zip").unlink()
    _archive(tmp_path / "data.npz", "epoch.npy")
    assert check.findings(tmp_path) == ["server.bin: a Java file"]


def test_a_compiled_file_is_judged_as_its_source(check, tmp_path):
    """An installed package has the bytecode too: the app's own writer passes, another module does not."""
    for folder in ("spacemissionstudio/ground_link/writers", "other"):
        (tmp_path / folder / "__pycache__").mkdir(parents=True)
        (tmp_path / folder / "__pycache__/yamcs.cpython-314.pyc").write_bytes(b"\x00 org.yamcs.Server")
    assert check.findings(tmp_path) == [f"other/__pycache__/yamcs.cpython-314.pyc: {text}"
                                        for text in ("the name of a tool", "a class name of Yamcs")]


def test_the_app_itself_passes(check, tmp_path):
    """The app's sources, as a folder and as a wheel: the writers may name the tools, and each exception is still needed."""
    wheel = tmp_path / "app.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        for path in (_TOOL / "spacemissionstudio").rglob("*"):
            if path.is_file() and path.suffix in (".py", ".md", ".yaml", ".json", ".txt"):
                archive.write(path, "spacemissionstudio/" + path.relative_to(_TOOL / "spacemissionstudio").as_posix())
        for name in ("LICENSE", "LICENSE.de", "THIRD_PARTY_NOTICES"):
            archive.write(_TOOL / name, f"spacemissionstudio-1.0.dist-info/licenses/{name}")
    assert check.findings(wheel) == []
    assert check.main([str(wheel)]) == 0
    allowed, check.ALLOWED = check.ALLOWED, ()
    try:
        assert len(check.findings(wheel)) == len(allowed)
    finally:
        check.ALLOWED = allowed
