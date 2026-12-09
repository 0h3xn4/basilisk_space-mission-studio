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
"""The user manual and keyboard shortcuts in the Help menu, offline
(UX/UI guidelines, "help and examples built in")."""

import re
from pathlib import Path

from PySide6.QtCore import QUrl

_TOOL = Path(__file__).resolve().parents[2]


def test_the_bundled_manual_is_the_current_manual():
    """The package copy matches USER_MANUAL.md and its images (run scripts/sync_help.py after edits)."""
    from spacemissionstudio.gui.help_dialog import HELP_DIR

    text = (_TOOL / "USER_MANUAL.md").read_bytes()
    assert (HELP_DIR / "USER_MANUAL.md").read_bytes() == text
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", text.decode("utf-8")):
        assert (HELP_DIR / image).read_bytes() == (_TOOL / image).read_bytes(), image


def test_the_bundled_model_pages_are_the_current_pages():
    """The package holds a copy of each page of docs/models/, for the Trace
    panel's Open model page (run scripts/sync_help.py after edits)."""
    from spacemissionstudio.gui.help_dialog import MODELS

    pages = sorted(page.name for page in (_TOOL / "docs" / "models").glob("*.md"))
    assert pages and sorted(page.name for page in MODELS.glob("*.md")) == pages
    for name in pages:
        assert (MODELS / name).read_bytes() == (_TOOL / "docs" / "models" / name).read_bytes(), name


def test_a_link_to_another_model_page_opens_it(qtbot):
    """On a model page, a link to another bundled page opens that page."""
    from spacemissionstudio.gui.help_dialog import MODELS, ManualDialog

    dialog = ManualDialog(manual=MODELS / "README.md", title="Model page")
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("lifetime.md"))
    assert dialog.path == MODELS / "lifetime.md"


def test_every_contents_link_of_the_manual_finds_its_section(qtbot):
    """Each in-manual link (the table of contents) jumps to a heading."""
    from spacemissionstudio.gui.help_dialog import ManualDialog

    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    text = (_TOOL / "USER_MANUAL.md").read_text(encoding="utf-8")
    anchors = re.findall(r"\]\(#([^)]+)\)", text)
    assert anchors
    for anchor in anchors:
        assert dialog.show_section(anchor), anchor


def test_links_to_other_sites_are_not_opened(qtbot, monkeypatch):
    """The dialog shows the address instead of opening a browser."""
    from PySide6.QtGui import QDesktopServices

    from spacemissionstudio.gui.help_dialog import ManualDialog

    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    dialog = ManualDialog()
    qtbot.addWidget(dialog)
    dialog.browser.anchorClicked.emit(QUrl("https://example.org/page"))
    assert opened == []
    assert "not opened" in dialog.link_note.text() and "example.org" in dialog.link_note.text()


def test_help_offers_the_manual_on_f1_and_the_shortcuts(qtbot):
    """F1, and the rail's Help button, open the manual; the shortcut list
    includes Run (Ctrl+R)."""
    from spacemissionstudio.gui.main_window import MainWindow

    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    assert window.manual_action.shortcut().toString() == "F1"
    assert window.shell.areas["help"].action is window.manual_action
    window.on_keyboard_shortcuts()
    table = window.settings_page.shortcuts_table
    shortcuts = {table.cell(r, 2) for r in range(table.row_count())}
    assert "Ctrl+R" in shortcuts and "F1" in shortcuts


def test_how_spacemissionstudio_computes_opens_its_page_with_links_to_the_models(qtbot, monkeypatch, tmp_path):
    """Help › How SpaceMissionStudio Computes (TR-R1a-26) opens its help
    page: the scenario, the build, the run and the results, each with
    links to the model pages, every link to a page that is bundled."""
    import re

    from PySide6.QtWidgets import QMessageBox

    from spacemissionstudio.gui import autosave
    from spacemissionstudio.gui.help_dialog import model_page
    from spacemissionstudio.gui.main_window import MainWindow

    monkeypatch.setattr(autosave, "_AUTOSAVE_DIR", tmp_path / "autosave")
    monkeypatch.setattr(autosave, "_RECOVERY_FILE", tmp_path / "autosave" / "recovery.json")
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Discard))
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    window.commands["help.how_computes"].action.trigger()
    dialog = window._model_dialog
    assert dialog is not None and dialog.windowTitle() == "How SpaceMissionStudio computes"
    from spacemissionstudio.engine.equations import HOW_COMPUTES_DOCS

    path, _anchor = model_page(HOW_COMPUTES_DOCS)
    text = path.read_text(encoding="utf-8")
    for heading in ("## 1. The scenario", "## 2. The build", "## 3. The run", "## 4. The results"):
        assert heading in text
    links = re.findall(r"\]\(([\w-]+\.md)\)", text)
    assert len(links) >= 10 and all(model_page(f"docs/models/{link}") is not None for link in links)


def test_help_pdf_documents_opens_the_installed_folder_or_says_why_it_is_off(qtbot, monkeypatch, tmp_path):
    """Help › PDF Documents (decision PDF-29): off, with the reason in its
    tooltip, where no installer put the PDF editions (a source checkout);
    on, and it opens the folder in the file manager, where one did. It is
    in the Help menu, after How SpaceMissionStudio Computes."""
    from PySide6.QtGui import QDesktopServices

    from spacemissionstudio import pdf_documents
    from spacemissionstudio.gui.main_window import MainWindow
    from spacemissionstudio.gui.menu_bar import MENUS

    help_menu = dict(MENUS)["&Help"]
    assert help_menu.index("help.pdf_documents") == help_menu.index("help.how_computes") + 1
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    monkeypatch.setattr(pdf_documents, "installed_folder", lambda: None)
    window = MainWindow(prompt_startup_fetch=False, check_autosave_recovery=False)
    qtbot.addWidget(window)
    action = window.commands.action("help.pdf_documents")
    assert not action.isEnabled()
    assert pdf_documents.NOT_INSTALLED in action.toolTip()
    assert window.on_pdf_documents() is False and opened == []

    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "SMS-UM.pdf").write_bytes(b"%PDF-1.7\n")
    monkeypatch.setattr(pdf_documents, "installed_folder", lambda: folder)
    assert window.on_pdf_documents() is True
    assert action.isEnabled() and pdf_documents.NOT_INSTALLED not in action.toolTip()
    assert [Path(url.toLocalFile()) for url in opened] == [folder]
