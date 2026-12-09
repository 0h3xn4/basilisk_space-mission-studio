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
"""Where the installers put the PDF editions (spacemissionstudio.pdf_documents,
decision PDF-29): the Windows setup's docs folder beside its Python, the
.deb's /usr/share/doc/spacemissionstudio/pdf, or none."""

from pathlib import Path

from spacemissionstudio import pdf_documents


def _pdfs(folder: Path) -> Path:
    folder.mkdir(parents=True)
    (folder / "SMS-UM.pdf").write_bytes(b"%PDF-1.7\n")
    return folder


def test_the_windows_setup_folder_beside_the_bundled_python_is_found(tmp_path):
    """The setup installs the Python in {app}\\python and the PDFs in
    {app}\\docs: the folder beside sys.prefix."""
    docs = _pdfs(tmp_path / "app" / "docs")
    (tmp_path / "app" / "python").mkdir()
    assert pdf_documents.installed_folder(tmp_path / "app" / "python", tmp_path / "none") == docs


def test_the_deb_folder_is_found(tmp_path):
    """The .deb's Python is /opt/spacemissionstudio/python; its PDFs are in
    /usr/share/doc/spacemissionstudio/pdf."""
    deb = _pdfs(tmp_path / "usr" / "share" / "doc" / "spacemissionstudio" / "pdf")
    assert pdf_documents.installed_folder(tmp_path / "opt" / "spacemissionstudio" / "python", deb) == deb
    assert pdf_documents.DEB_FOLDER == Path("/usr/share/doc/spacemissionstudio/pdf")


def test_no_folder_without_a_pdf_edition(tmp_path):
    """A source checkout, a wheel, or a docs folder without SMS-*.pdf: none."""
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "notes.pdf").write_bytes(b"%PDF-1.7\n")
    assert pdf_documents.installed_folder(tmp_path / "python", tmp_path / "missing") is None
