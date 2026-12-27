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
"""Every link of the help in the app leads somewhere an installed user can
read (audit 2026-12, BLD-03): a bundled page and its section, a PDF
edition the installers carry with its chapter and section, or the
address of a page that is in neither. Before the fix, 86 links ended at
"read it in the SpaceMissionStudio folder", a folder an installed user
does not have."""

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QUrl

_TOOL = Path(__file__).resolve().parents[2]
_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)")
_FENCE = re.compile(r"^[ \t]{0,3}(```|~~~)")


def _links(page: Path) -> list[str]:
    """The link targets of a Markdown page (not images, not in code)."""
    links, fenced = [], False
    for line in page.read_text(encoding="utf-8").splitlines():
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if not fenced:
            links += _LINK.findall(re.sub(r"`[^`]*`", "", line))
    return links


def _bundled_pages() -> list[Path]:
    from spacemissionstudio.gui.help_dialog import HELP_DIR, MANUAL, MODELS

    return [MANUAL, *sorted(MODELS.glob("*.md")), *sorted((HELP_DIR / "docs").glob("*.md"))]


def _pdf_names() -> list[str]:
    return sorted(path.name for path in (_TOOL / "docs" / "pdf").glob("SMS-*.pdf"))


def _sync_help():
    spec = importlib.util.spec_from_file_location("sync_help", _TOOL / "scripts" / "sync_help.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    return module


@pytest.fixture
def no_viewer(monkeypatch):
    """No PDF viewer or browser opens during the test: the URLs asked for."""
    from PySide6.QtGui import QDesktopServices

    opened: list[QUrl] = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    return opened


def test_every_link_of_the_help_leads_to_something_an_installed_user_can_read(qtbot, monkeypatch, no_viewer):
    """Each link of the manual and of the model pages opens a bundled page
    (and its section, when it names one), names the PDF edition and the
    chapter that hold it, or shows the address of a page of the
    repository that is in no PDF. None ends at a folder the user does not
    have, or at "not found"."""
    from spacemissionstudio import pdf_documents
    from spacemissionstudio.gui.help_dialog import HELP_DIR, ManualDialog

    monkeypatch.setattr(pdf_documents, "installed_folder", lambda *a, **k: None)  # a wheel: no PDFs installed
    pdfs = _pdf_names()
    assert pdfs
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dead, count = [], 0
    for page in _bundled_pages():
        for link in _links(page):
            if re.match(r"^[a-z]+:", link):
                continue  # other sites: test_help.py
            count += 1
            if dialog.path != page:
                dialog.load(page)
            dialog._set_note("")
            dialog.browser.anchorClicked.emit(QUrl(link))
            path, _, fragment = link.partition("#")
            note = dialog.link_note.text() if dialog.link_note.isVisibleTo(dialog) else ""
            if not note:  # a bundled page, at its section
                if dialog.path.resolve().is_relative_to(HELP_DIR.resolve()) and (
                        not fragment or fragment in dialog._anchors):
                    continue
            elif any(name in note for name in pdfs):  # the place in the PDF: the tests below
                continue
            elif (address := re.search(r"https://github\.com/\S+/blob/develop/(\S+)", note)) and (
                    _TOOL.parent / address[1].partition("#")[0]).exists():
                continue
            dead.append(f"{page.name}: {link} -> {note or dialog.path.name}")
    assert count > 150
    assert not dead, f"{len(dead)} dead help links:\n" + "\n".join(dead)
    assert not no_viewer  # without installed PDFs nothing is opened


def test_a_link_to_a_how_to_guide_opens_the_installed_pdf_and_names_the_chapter(qtbot, monkeypatch, tmp_path,
                                                                                    no_viewer):
    """With the PDFs installed (the .deb, the Windows setup), a link to a
    page of the How-to Guide opens SMS-HOWTO.pdf in the PDF viewer and
    says which chapter and section to read."""
    from spacemissionstudio import pdf_documents
    from spacemissionstudio.gui.help_dialog import ManualDialog

    (tmp_path / "SMS-HOWTO.pdf").write_bytes(b"%PDF-1.7\n")
    monkeypatch.setattr(pdf_documents, "installed_folder", lambda *a, **k: tmp_path)
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("docs/user-manual/command-line.md#reproduce-a-result"))
    assert [Path(url.toLocalFile()) for url in no_viewer] == [tmp_path / "SMS-HOWTO.pdf"]
    note = dialog.link_note.text()
    assert dialog.link_note.isVisibleTo(dialog)
    assert "How-to Guide" in note and "SMS-HOWTO.pdf" in note
    assert re.search(r"chapter \d+, Use the command line", note), note
    assert "section “Reproduce a result”" in note
    assert "SpaceMissionStudio folder" not in note


def test_without_installed_pdfs_the_note_names_the_pdf_and_the_source(qtbot, monkeypatch, no_viewer):
    """In a wheel or a source checkout no PDF is installed: the note names
    the PDF edition and its chapter, and no file of the source tree
    (UI-43: an installed app does not have them)."""
    from spacemissionstudio import pdf_documents
    from spacemissionstudio.gui.help_dialog import ManualDialog

    monkeypatch.setattr(pdf_documents, "installed_folder", lambda *a, **k: None)
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("docs/troubleshooting.md#the-results-plot-stays-blank"))
    note = dialog.link_note.text()
    assert not no_viewer
    assert "SMS-UM.pdf" in note and "Annex B, Troubleshooting" in note, note
    assert "section “The Results plot stays blank”" in note
    assert "docs/" not in note and ".md" not in note


def test_a_page_before_chapter_1_is_named_as_such():
    """A bundle's page without a chapter number (the How-to Guide's "Find
    your task") is named with where it is."""
    from spacemissionstudio.gui.help_dialog import MANUAL, link_target

    target = link_target(MANUAL, "docs/user-manual/README.md")
    assert target.pdf is not None and target.place() == (
        "the How-to Guide (SMS-HOWTO.pdf), the part “Find your task” before chapter 1")


def test_a_link_from_a_model_page_to_the_manual_opens_the_bundled_manual(qtbot):
    """The model pages are bundled one folder down from where they live in
    the repository; a link to a page that is bundled still opens it."""
    from spacemissionstudio.gui.help_dialog import MANUAL, MODELS, ManualDialog, link_target

    target = link_target(MODELS / "lifetime.md", "../../USER_MANUAL.md")
    assert target.page == MANUAL
    target = link_target(MANUAL, "docs/models/value-marks.md")
    assert target.page == MODELS / "value-marks.md"
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("docs/models/link-data-and-power.md#the-atmospheric-gases-atmospheric_loss"))
    assert dialog.path == MODELS / "link-data-and-power.md"
    assert not dialog.link_note.isVisibleTo(dialog)


def test_a_page_in_no_pdf_shows_its_address_without_opening_it(qtbot, no_viewer):
    """A page that is neither bundled nor in a PDF (a decision log, the
    history) shows its address for the user to open elsewhere: the app
    works offline and opens no browser."""
    from spacemissionstudio.gui.help_dialog import MODELS, ManualDialog

    dialog = ManualDialog(manual=MODELS / "thermal.md", title="Model page")
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("../developer/thermal-decisions.md"))
    note = dialog.link_note.text()
    assert ("https://github.com/0h3xn4/basilisk_space-mission-studio/blob/develop/"
            "SpaceMissionStudio/docs/developer/thermal-decisions.md") in note
    assert not no_viewer


def test_the_bundled_page_map_is_current():
    """The map of the repository's pages to the PDF editions
    (help/page_map.json) is what scripts/sync_help.py writes from
    scripts/build_pdf_docs.py and the Markdown sources now (run the script
    after an edit of a document or of the list of PDFs)."""
    from spacemissionstudio.gui.help_dialog import PAGE_MAP

    assert json.loads(PAGE_MAP.read_text(encoding="utf-8")) == _sync_help().page_map()


def test_the_page_map_is_package_data():
    """The wheel carries the page map with the help (pyproject.toml)."""
    text = (_TOOL / "pyproject.toml").read_text(encoding="utf-8")
    assert '"help/page_map.json"' in text
